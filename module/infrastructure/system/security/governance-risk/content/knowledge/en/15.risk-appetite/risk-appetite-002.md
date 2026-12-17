# Risk tolerance

Risk tolerance is the specific level of variation or deviation an organization permits around a defined objective, target, or risk level within a given context and timeframe. Tolerance helps translate enterprise-level risk appetite direction into limits applicable to services, processes, units, and operations. As a result, managers know when outcomes remain within permitted bounds, when to increase monitoring, and when to halt, remediate, or escalate.

In the SECURITY_GOVERNANCE_RISK program, risk tolerance supports asset identification, likelihood and impact assessment, response selection, accountability assignment, and residual risk monitoring. An organization should define tolerance for critical objectives and risks, tying each threshold to an indicator, data source, owner, and breach action. Publishing only a generic risk appetite statement without operational limits makes consistent application difficult for units and makes it hard for leadership to know when to intervene.

## 1. What is risk tolerance?

Risk tolerance describes the acceptable level of deviation or variation around a specific objective. It answers the question: "Within this scope of operations, how far can results deviate from the objective before the organization must act or escalate?"

For example, an organization sets an objective to maintain an online payment service at high availability. Tolerance may be expressed by maximum outage duration within a measurement period, failed transaction rate, recovery time, or number of transactions potentially affected. When an indicator approaches a threshold, the unit increases monitoring and prepares measures; when it exceeds the threshold, treatment and reporting mechanisms must be triggered as prescribed.

Risk tolerance should be tied to:

- **Objective:** the outcome the organization or unit aims to achieve.
- **Scope:** the applicable service, process, asset, unit, data, or risk type.
- **Indicator or criteria:** how deviation or exposure is measured.
- **Thresholds:** permitted, alert, and escalation values or conditions.
- **Timeframe:** measurement window, monitoring cadence, or validity period.
- **Owner:** the person accountable for monitoring and taking action.
- **Response mechanism:** what must be done when the indicator approaches, hits, or exceeds the threshold.

A tolerance statement such as "disruption risk is low" may be useful for directional guidance, yet it is insufficient for operations without criteria explaining what "low" means. The organization must specify it using an appropriate qualitative scale or quantitative metrics.

## 2. Distinguishing risk appetite, risk tolerance, risk capacity, and risk limit

These terms are related but serve different decision levels. Consistent usage should be established in policies and risk records to avoid treating them as synonyms.

| Concept | Vietnamese term | Meaning | Question answered |
|---|---|---|---|
| Risk appetite | Khẩu vị rủi ro | Type and level of risk an organization is willing to pursue or accept to achieve objectives | How much risk is the organization willing to accept to achieve its objectives? |
| Risk tolerance | Mức dung sai rủi ro | Specific level of variation or deviation acceptable around an objective in a defined context | How much can an objective deviate before action is needed? |
| Risk capacity | Năng lực chịu đựng rủi ro | Maximum level of risk an organization can absorb without threatening viability or critical objectives | What is the ultimate limit the organization cannot exceed? |
| Risk limit | Giới hạn rủi ro | Specific threshold allocated to a unit, activity, portfolio, or risk type | What maximum level of risk is a unit or activity permitted to carry? |
| Risk criteria | Tiêu chí rủi ro | Measures, rating scales, and rules used to analyze, compare, and decide | By what rules is risk evaluated and rated? |

The relationship can be viewed from enterprise level down to operations: risk capacity sets the maximum bearing limit; risk appetite defines the level and types of risk the organization proactively accepts; risk tolerance specifies the deviation around objectives; and risk limits allocate thresholds to units or activities to keep risk within defined bounds. Risk criteria are the set of rules used to measure and evaluate these levels.

```mermaid
flowchart TD
    A[Risk capacity<br/>Maximum bearing limit] --> B[Risk appetite<br/>Risk acceptance direction]
    B --> C[Risk tolerance<br/>Deviation around objectives]
    C --> D[Risk limits<br/>Limits for units and activities]
    E[Risk criteria<br/>Scales and evaluation rules] --> C
    E --> D
    D --> F[Indicators, alerts, and actions]
```

The diagram illustrates conceptual relationships rather than a mandatory hierarchy for every organization. Some organizations use appetite and tolerance closely together; what matters is that internal documentation defines them clearly and consistently. Tolerance is also not a permanently accepted risk level: it must be reviewed when objectives, the environment, or bearing capacity change.

### 2.1. Illustrative distinction example

An organization providing payment services may:

- Establish low **risk appetite** for payment data loss or breaches of mandatory obligations.
- Establish **risk tolerance** for service availability, such as a cap on outage duration within a measurement period.
- Establish **risk capacity** based on financial capability, redundancy, recovery capability, and maximum bearable impact.
- Allocate **risk limits** to each platform, supplier, or operational unit.
- Use **risk criteria** to assess severity, likelihood, and impact of each scenario.

Numerical thresholds in real scenarios must be derived from BIA, operational data, obligations, technical capabilities, and decisions of authorized levels. Avoid copying sample numbers from another organization.

## 3. Why is defining risk tolerance necessary?

Appetite statements are typically strategic and can be hard to apply directly in daily work. Tolerance turns direction into signals that can be monitored and acted upon.

Key benefits include:

- **Creating operational boundaries:** units understand which outcomes or exposure levels remain permitted.
- **Early detection:** indicators approaching thresholds enable action before limits are breached.
- **Resource prioritization:** focus investment where risk exceeds or is trending toward exceeding tolerance.
- **Clarifying accountability:** specifies who monitors, who acts, and who decides when thresholds are breached.
- **Supporting escalation:** provides objective triggers for reporting to leadership rather than relying on intuition.
- **Consistent comparison:** helps units evaluate risk using common criteria and timeframes.
- **Demonstrating governance:** preserves rationale for threshold setting, monitoring results, and treatment decisions.

Without tolerance, two units may interpret the same appetite differently. One unit might consider a minor incident acceptable, while another escalates immediately. Conversely, overly granular thresholds disconnected from objectives and data generate low-value alerts.

## 4. Principles for establishing risk tolerance

### 4.1. Start from objectives and impact

Tolerance must align with the objective being protected. Before setting thresholds, the organization needs to identify the objective, stakeholders, criticality, consequences of failure, and measurement timeframe. Objectives may include sustaining services, protecting data, meeting obligations, ensuring transaction accuracy, or maintaining recovery capability.

A broad objective such as "protect data" should be broken down into more concrete outcomes: preventing unauthorized data access, detecting and containing incidents in a timely manner, maintaining integrity, and deleting data when purpose or retention obligations expire.

### 4.2. Grounded in appetite and capacity

Tolerance must not exceed established appetite or capacity. If appetite for a risk type is very low, operational thresholds must reflect that posture. Where breaching tolerance could threaten viability or critical objectives, limits should be evaluated against capacity and escalated to leadership.

### 4.3. Grounded in data and evidence

Thresholds should be based on operational data, incident history, test results, impact assessments, obligations, recovery capability, and forecasts. When data is lacking, the organization may use qualitative scales or conservative assumptions, while documenting confidence levels and data improvement plans.

### 4.4. Measurable and actionable

A good tolerance specifies how to measure, data sources, accountable persons, frequency, and actions upon hitting thresholds. If a threshold cannot be measured or no one receives the alert, it adds little governance value.

### 4.5. Distinguish alert levels from breach levels

An organization may establish multiple zones:

- **Normal zone:** indicator is within expected range; continue operation and monitoring.
- **Alert zone:** indicator is approaching the limit; increase monitoring, analyze root causes, and prepare actions.
- **Tolerance breach zone:** the limit has been exceeded; trigger treatment, notification, and escalation as defined.
- **Critical zone:** risks exceeding capacity, violating obligations, or causing severe impact; require urgent action and senior decisions.

Zones need clear thresholds and should avoid excessive tiers that confuse operators. Alert thresholds must provide enough lead time to act before tolerance is breached.

### 4.6. Proportionate to criticality

Not every asset or service needs the same tolerance. Critical services, sensitive data, or strictly regulated activities may require tighter tolerances. However, differences must be justified and approved; thresholds should not be relaxed merely because a unit lacks resources.

### 4.7. Owned and approved

Each tolerance requires an owner for monitoring and an approval level aligned with the risk level. Those setting thresholds must understand business impact; GRC and information security functions support methodology, data, and controls; authorized leadership decides key limits.

## 5. Process for defining and approving risk tolerance

A structured process ensures tolerance reflects objectives and is operable.

```mermaid
flowchart TD
    A[Define objectives and scope] --> B[Identify assets and risk scenarios]
    B --> C[Assess impact and obligations]
    C --> D[Review appetite and capacity]
    D --> E[Select indicators, data, and measurement method]
    E --> F[Propose normal, alert, and breach thresholds]
    F --> G[Consult owners, operations, GRC, and relevant functions]
    G --> H[Approve per authority]
    H --> I[Deploy monitoring and escalation]
    I --> J[Evaluate results and review periodically]
    J --> E
```

### 5.1. Step 1 – Define objectives and scope

Specify the objective being protected, applicable service or process, related assets, accountable unit, dependencies, and measurement timeframe. A tolerance for one service should not be vaguely applied organization-wide when services differ in criticality.

### 5.2. Step 2 – Identify risk scenarios

Describe situations that could cause deviation from objectives: causes, events, affected assets, and consequences. Risks across confidentiality, integrity, availability, privacy, compliance, suppliers, and business continuity must be considered.

### 5.3. Step 3 – Assess impact and obligations

Analyze impacts on customers, finances, operations, legal, contracts, reputation, and human safety. Identify mandatory limits from laws, regulations, SLAs, or contracts. Internal tolerance must not relax external obligations.

### 5.4. Step 4 – Align with appetite and capacity

Check the risk types and acceptance levels established by authorized levels. Review the organization's bearing limits and recovery capabilities. If objectives or data indicate that a proposed tolerance could exceed appetite or threaten capacity, adjust the proposal or escalate to a higher level.

### 5.5. Step 5 – Select indicators and measurement methods

Indicators may be quantitative or qualitative. Quantitative indicators fit when reliable data exists, such as outage duration, failed transaction rate, number of affected records, or vulnerability remediation time. Qualitative scales fit when data is scarce or impact is hard to quantify, though criteria for each level must be described.

For quantitative indicators, define the formula, denominator, unit of measure, time window, data source, and handling of missing data. For qualitative indicators, define rating criteria and responsible evaluators.

### 5.6. Step 6 – Propose thresholds and responses

Propose normal, alert, and tolerance breach thresholds; specify actions, alert recipients, response timelines, and escalation levels. Verify whether alert thresholds occur early enough for the organization to act before consequences become irreversible.

### 5.7. Step 7 – Consult and verify feasibility

Consult the risk owner, asset/service owner, control owner, operations, GRC, information security, legal, compliance, and suppliers where relevant. Verify measurement capability, data quality, costs, dependencies, and ability to execute actions when thresholds are breached.

### 5.8. Step 8 – Approve and publish

Submit to the authorized level per the delegation matrix. Decisions must record the objective, scope, indicators, thresholds, rationale, assumptions, owner, effective date, review frequency, and escalation mechanism. After approval, communicate to affected units and update risk registers, dashboards, or operational procedures.

### 5.9. Step 9 – Monitor and review

Track indicators at an appropriate cadence, note trends, and handle alerts. Review tolerance when objectives, architecture, suppliers, obligations, appetite, or capacity change; after major incidents; or when thresholds are repeatedly breached or so easily met that they are no longer useful.

## 6. Types of tolerance and example indicators

Tolerance can apply across multiple dimensions of information security. A single metric rarely captures risk fully, so a concise set of indicators reflecting the objective should be selected.

| Domain | Objective | Potential tolerance indicators or criteria |
|---|---|---|
| Availability | Sustain essential services | Outage duration, availability rate, recovery time |
| Integrity | Accurate data and transactions | Number of discrepant transactions, error record rate, unauthorized changes |
| Confidentiality | Prevent unauthorized disclosure | Verified events by severity, number of sensitive records affected |
| Access management | Appropriate and reviewed permissions | Rate of unreviewed privileged accounts, access revocation time |
| Vulnerability management | Reduce exposure duration | Vulnerability age by severity, SLA remediation rate |
| Incident response | Timely detection and containment | Time to detect, time to contain, time to recover |
| Privacy | Process data per purpose and obligations | Verified violations, rate of individual requests handled on time |
| Suppliers | Maintain third-party controls | Critical suppliers with overdue findings, outages exceeding thresholds |
| Compliance | Meet mandatory obligations | Material non-conformities, finding remediation time |
| Resilience | Recover within limits | RTO/RPO test results, percentage of recovery plans meeting criteria |

Indicators are reference options only. Organizations must determine specific thresholds based on objectives, data, obligations, and operational capability. For certain obligations, tolerance may be defined by a non-violation condition; in such cases, clearly describe the violation type, scope, and detection method.

## 7. Quantitative and qualitative tolerance

### 7.1. Quantitative tolerance

Quantitative tolerance uses numerical values or ratios compared against thresholds. Examples:

- Total outage duration in a month.
- Failed transaction rate within a time window.
- Number of privileged accounts unreviewed past due date.
- Critical vulnerability remediation time.
- Number of data records affected in an incident.

The advantage is ease of tracking trends and triggering automated alerts. The limitation is creating a false sense of precision if data is incomplete, definitions change, or denominators are inconsistent. Data quality and context must be verified before drawing conclusions.

### 7.2. Qualitative tolerance

When reliable quantification is not feasible, the organization may use rating tiers such as low, medium, high, or very high. Each tier needs clear criteria describing impact, scope, duration, affected parties, and obligations.

Example qualitative descriptions for data disclosure risk:

| Level | Illustrative description |
|---|---|
| Low | Low-sensitivity internal data, small scope, retrievable, causing no significant impact |
| Medium | Internal data or a portion of customer data affected, requiring controlled investigation and remediation |
| High | Sensitive data or many customers affected, with significant impact on operations or obligations |
| Very high | Severe, widespread impact with potential major consequences for individuals, critical services, or ability to meet obligations |

These are illustrative examples only. Organizations must tailor descriptions to data classification, laws, and approved risk criteria. When using qualitative scales, evaluators must document rationale and evidence to reduce subjectivity.

### 7.3. Combining both approaches

Some risks require both quantitative metrics and qualitative judgment. For example, the number of affected records is quantitative, while sensitivity, potential harm, and notification obligations require contextual assessment. Combining them avoids wrong conclusions when a small number still carries severe consequences.

## 8. Alert thresholds, tolerance breaches, and escalation

Tolerance is only useful when the organization defines how to respond. Distinguish between "approaching threshold," "breaching threshold," and "threatening capacity." Each state carries different actions and recipients.

| State | Signal | Typical action |
|---|---|---|
| Normal | Indicator within expected zone | Owner monitors on schedule and retains data |
| Early warning | Indicator approaching threshold or worsening trend across periods | Increase monitoring, analyze root causes, prepare measures, and notify contacts |
| Tolerance breach | Indicator or condition exceeds approved limit | Activate treatment plan, notify risk owner and management, reassess residual risk |
| Critical / threatens capacity | Risk of impacting survival objectives, mandatory obligations, or critical services | Activate emergency mechanism, escalate to top level per policy, consider limiting or halting activity |

### 8.1. Designing alert thresholds

Alert thresholds must account for the time needed to act. If the organization only alerts at the exact moment tolerance is breached, units may lack sufficient time to prevent consequences. For trending indicators, rate of change, rolling window averages, or forecasts can enable early detection.

For example, if tolerance is a maximum monthly outage duration, alerts should trigger when cumulative outage approaches the threshold or when a single incident could consume most of the remaining tolerance. Calculation methods must be published so units do not interpret them differently.

### 8.2. Handling tolerance breaches

When a threshold is exceeded, units should:

1. Verify data and trigger conditions to rule out measurement errors.
2. Notify the owner and relevant functions within defined timelines.
3. Assess current impact, continuation scenarios, and residual risk.
4. Implement immediate measures to limit impact or restore the objective.
5. Analyze root causes and identify corrective actions.
6. Escalate if exceeding authority, appetite, or threatening capacity.
7. Record decisions, accountable persons, timelines, and evidence.
8. Monitor until indicators return within range and verify control effectiveness.

Do not automatically raise tolerance to turn a breach into a "pass." If a threshold is no longer suitable, it must be reassessed based on objectives, data, risk, and authority, with rationale recorded.

## 9. Roles and responsibilities

Establishing and operating tolerance requires coordination across leadership, business units, risk owners, and specialist functions.

| Role | Responsibilities |
|---|---|
| Board / governing body | Oversee overall risk direction and approve or oversee appetite per governance model |
| Executive management | Translate appetite into enterprise objectives and limits, allocate resources, and address issues beyond unit authority |
| Risk owner | Propose tolerance for assigned risks, monitor indicators, assess breaches, and coordinate treatment |
| Business / service owner | Define objectives, business impact, service requirements, and acceptable deviation |
| Control owner | Operate controls, supply data, and provide evidence of effectiveness |
| GRC / Risk management | Develop methodology, check consistency, aggregate reporting, and track escalations |
| Information Security | Advise on threats, weaknesses, technical measures, and security indicators |
| Legal / Compliance / Privacy | Identify mandatory obligations and limits that cannot be relaxed by internal decision |
| Data / system / asset owner | Provide asset information, classification, dependencies, and impact |
| Internal Audit / Assurance | Independently assess design and operation of tolerance mechanisms within assigned scope |

### 9.1. Reference RACI matrix

| Activity | Executive management | Risk owner | Business / service owner | GRC / InfoSec | Control owner | Legal / Compliance |
|---|---|---|---|---|---|---|
| Define objectives and scope | A | C | R | C | I | C |
| Propose tolerance indicators and thresholds | I | A | R | R/C | C | C |
| Assess alignment with appetite/capacity | A | R | C | R/C | I | C |
| Approve tolerance per authority | A | R (submit) | C | C | I | C |
| Monitor indicators | I | A | R | C | R | I |
| Handle threshold breaches | I/A depending on level | A/R | R | C | R | C |
| Escalate beyond authority | A | R | C | C | I | C |
| Review and propose changes | A | R | R | C | C | C |

R is Responsible, A is Accountable, C is Consulted, I is Informed. This matrix is illustrative; organizations must tailor it to actual delegations. Each activity needs one clear accountable role.

## 10. Records and evidence of risk tolerance

Organizations must keep records demonstrating that tolerance is soundly established, duly approved, and operationally monitored. A tolerance record may include:

| Field | Content |
|---|---|
| Tolerance ID | Unique identifier |
| Objective | Outcome or objective to be protected |
| Scope | Unit, service, process, asset, or risk type |
| Related risk appetite | Appetite statement or direction being operationalized |
| Indicator / criteria | Name, definition, unit of measure, and formula |
| Normal threshold | Expected operating range |
| Alert threshold | Level triggering monitoring or early action |
| Tolerance threshold | Permitted deviation limit |
| Data source | System, report, provider, and verification method |
| Time window | Calculation period or measurement cadence |
| Owner | Person responsible for monitoring and action |
| Approver | Person or body granting approval |
| Escalation mechanism | Recipients, timelines, and escalation conditions |
| Rationale | BIA, historical data, risk assessment, obligations, and assumptions |
| Effective / review date | Start date and next review date |
| Change history | Version, reason, approvals, and impact of change |

Supporting evidence may include approval minutes, data analyses, BIA reports, test results, dashboards, alerts, breach handling logs, and adjustment decisions. Evidence must show source, timestamp, accountable person, and traceability.

## 11. Example: defining tolerance for an online payment service

An organization operates an online payment service for customers and partners. The service depends on an application platform, identity system, transaction database, network, and infrastructure providers. The objective is to process transactions accurately, protect data, and sustain service per commitments.

### 11.1. Identifying objectives and risks

The business unit defines objectives for availability, transaction accuracy, and data protection. Risk scenarios include infrastructure outage, integration errors, privileged account compromise, transaction data alteration, and supplier service failure.

### 11.2. Defining indicators and thresholds

The organization may choose the following indicators. Values in the table only illustrate threshold structuring, not recommended standards for all services:

| Objective | Indicator | Illustrative alert zone | Illustrative tolerance | Action upon breach |
|---|---|---|---|---|
| Sustain service | Total outage duration in measurement window | Approaching most of allocated tolerance | Time limit approved from BIA and SLA | Activate recovery plan, notify risk owner, and assess supplier |
| Accurate transactions | Verified discrepant transaction rate | Abnormal increase vs. baseline | Deviation threshold approved by transaction impact | Pause affected flow as needed, reconcile, and remediate |
| Protect data | Verified unauthorized access events | Anomalous signs or high-confidence alerts | Zero-tolerance condition for severe events defined in policy | Activate incident response, contain, and assess notification obligations |
| Resilience | Recovery test results vs. target | Deviation or degrading trend | Approved RTO/RPO targets | Adjust plan, add capacity, and escalate if unmet |

The organization sets specific values based on BIA, historical data, service commitments, technical capabilities, obligations, and acceptable risk levels. For severe events such as unauthorized access to sensitive data, tolerance may be defined by a non-occurrence condition rather than setting a generic event count.

### 11.3. Approval and operation

The risk owner collaborates with the service owner, technology, information security, GRC, and legal to prepare the proposal. Executive management or a delegated level reviews thresholds and escalation actions. Once approved, indicators are placed on dashboards, alert recipients are assigned, and data sources are periodically checked.

If cumulative outage duration approaches the threshold, the operations team increases monitoring and prepares failover. If tolerance is breached, the risk owner triggers treatment workflows, reassesses residual risk, and reports to authorized levels. Afterward, the organization analyzes root causes, updates assumptions, and considers whether recovery capability needs adjustment.

## 12. Reviewing and changing tolerance

Tolerance is not a fixed value. It must be reviewed when context or bearing capability changes. Trigger events may include:

- Changes in business objectives, criticality, or service commitments.
- Changes in architecture, technology, data, processes, or suppliers.
- Major incidents, rising incident trends, or near misses indicating unsuitable thresholds.
- Repeated tolerance breaches or continuous operation in the alert zone.
- New BIA results, recovery tests, or risk assessments.
- Changes in risk appetite, capacity, budget, or resources.
- Changes in laws, regulations, contracts, or customer requirements.
- Indicators no longer measuring the objective accurately or unreliable data sources.

Changing tolerance requires impact analysis, data, rationale, options, proposer, and duly authorized approval. Avoid relaxing thresholds merely to mask repeated limit breaches. When appetite or capacity changes, related tolerances and risk limits must be re-evaluated.

## 13. Common mistakes

- **Using appetite in place of tolerance:** strategic statements fail to translate into measurable, actionable operational thresholds.
- **Not linking tolerance to objectives:** setting a number without knowing which outcome it protects.
- **Setting thresholds by intuition:** lacking data, BIA, obligations, or impact assessments as basis.
- **Confusing tolerance with risk limit:** failing to distinguish deviation around an objective from limits allocated to a unit or activity.
- **Lacking early alert thresholds:** detecting issues only after limits are exceeded, leaving no time to react.
- **Using unreliable metrics:** inconsistent definitions, denominators, time windows, or data sources.
- **Too many indicators:** generating alert noise and increasing monitoring cost without improving decisions.
- **No owner or escalation mechanism:** thresholds are breached without anyone accountable for acting.
- **Relaxing tolerance to legitimize violations:** changing thresholds without root cause analysis or proper authority.
- **Ignoring external obligations:** setting internal tolerance that conflicts with legal or contractual limits.
- **Not reviewing after changes:** outdated thresholds no longer fit new technology, services, or criticality.

## 14. Self-check on risk tolerance quality

When reviewing a tolerance, ask:

- Is the tolerance linked to a specific objective, service, asset, or risk scenario?
- Is it clearly distinguished from appetite, capacity, risk limit, and risk criteria?
- Are thresholds grounded in data, BIA, obligations, and impact assessment?
- Does the indicator have a definition, formula, time window, and reliable data source?
- Is there an alert threshold early enough to act before breaching tolerance?
- Are owner, approver, and alert recipients designated?
- Are breach actions and escalation mechanisms clear?
- Does tolerance stay within appetite and avoid threatening capacity?
- Are legal and contractual obligations reviewed separately?
- Is there evidence of approval, monitoring, handling, and change history?
- Are trigger events and an appropriate review cadence defined?

Risk tolerance enables an organization to turn risk appetite into operational limits that can be tracked and accounted for. When each threshold is tied to an objective, data, owner, authority, and concrete action, units can detect deviations early, handle breaches consistently, and escalate in time. This helps leadership understand where residual risk stands against approved limits and decide when to adjust controls, resources, or objectives.
