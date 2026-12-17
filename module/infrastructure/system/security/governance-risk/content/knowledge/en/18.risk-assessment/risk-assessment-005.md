# Determining Impact

## Introduction: the same event can cause multiple levels of impact

An online service provider discovers its customer database is unreachable. In the first hour, operations sees only one service disrupted. After investigating, the organization realizes this system also supports payments, customer care, and partner reconciliation. If the service stays down for an extended period, customers cannot complete transactions, revenue is affected, staff must process manually, contractual obligations may be breached, and customer trust erodes. The actual impact is therefore far broader than the initial technical fault.

In risk assessment, **impact** describes the severity of consequences to assets, people, services, objectives, and stakeholders if a risk scenario occurs. Determining impact helps the organization understand what could be harmed, how severely, across what scope, and over what timeframe. It is a vital input for determining risk levels, comparing against risk appetite, and selecting response measures.

In the **SECURITY_GOVERNANCE_RISK** module, impact assessment links asset identification to governance decisions: which systems need protection prioritized, which data types carry major consequences if exposed or altered, which services need restoration first, who holds authority to accept risk, and what evidence is needed for accountability. Impact must be determined against specific scenarios and organizational objectives, not merely based on an asset name or a generic score.

## 1. What is impact in risk assessment?

Impact is the degree of consequence that may arise when a risk event occurs. Consequences can be direct or indirect, immediate or prolonged, affecting a single asset or spreading across multiple services and stakeholders.

For example, if an administrative account is compromised, consequences may include:

- The attacker views or copies sensitive data.
- System configurations are altered, causing service outage.
- Transaction data is modified, rendering report figures inaccurate.
- The organization must investigate, recover, and notify under applicable obligations.
- Customers lose trust or discontinue using the service.
- Staff must work manually, increasing costs and processing time.

A quality impact assessment must answer:

1. Which assets, services, processes, individuals, or objectives are affected?
2. What types of consequences can occur: financial, operational, data, legal, customer, reputational, safety, or strategic?
3. What is the severity of effect across each dimension?
4. How many systems, records, users, customers, or locations are in the affected scope?
5. How long do consequences last and to what extent can recovery occur?
6. Are there dependencies or cascading effects that broaden consequences?
7. What basis supports the assessment and what remains uncertain?
8. How can existing measures limit consequences?

Impact is not the probability of an event occurring. A scenario may have low likelihood yet cause very severe consequences. Conversely, an event occurring frequently may cause only minor impact each time. These two factors must be assessed separately before being combined into a risk level per the organization's methodology.

### Distinguishing impact, likelihood, and risk

| Concept | Question | Example |
| --- | --- | --- |
| Impact | If the scenario occurs, how severe are the consequences? | Losing the payment service for 8 hours affects transactions and customers. |
| Likelihood | How frequently or easily could the scenario occur within a defined timeframe? | Likelihood is evaluated based on exposure, threats, weaknesses, and data. |
| Risk | Combining likelihood and impact per assessment methodology to determine risk level | A scenario with medium likelihood and very high impact may require priority treatment. |

Impact should not be lowered merely because the event is unlikely to happen. If consequences could be very large, that information must remain intact so decision-makers clearly see the severe scenario. Likelihood is evaluated in its own section.

## 2. Identifying affected subjects and scope

Before scoring, determine precisely what could be affected. A vague scenario like "system is attacked" is insufficient to estimate consequences. One must know which system, what type of data it processes, which service it supports, and which components it depends on.

### 2.1. Starting from assets and objectives

Assessment subjects may include:

- **Information and data:** personal data, customer records, transactions, financials, source code, trade secrets, and operational data.
- **Applications and platforms:** business applications, databases, APIs, identity services, cloud platforms, and integration systems.
- **Infrastructure:** servers, networks, storage, endpoints, security appliances, and physical facilities.
- **Services and processes:** payments, sales, customer care, manufacturing, reporting, and human resources management.
- **People and stakeholders:** customers, employees, partners, vendors, and communities.
- **Organizational objectives:** revenue, operational capability, obligations, service quality, trust, and strategic goals.

An asset name is not the final target of the assessment. One must trace from the asset to the services and objectives the asset supports. A server may have low hardware value yet support the shared identity system for the entire enterprise; the impact when that server goes down can be immense.

### 2.2. Defining the scope of effect

Scope must clarify:

- Number of systems, devices, locations, or units involved.
- Number of files, records, or data types affected.
- Number of customers, employees, partners, or users who could suffer consequences.
- Sensitivity level and personal identifiability of the data.
- Dependent services and disrupted processes.
- Geographic scope and vendors involved.
- Start time, detection time, and expected recovery time.

Record count alone should not serve as a proxy for impact. A small set of records containing privileged credentials or highly sensitive data can create greater consequences than many ordinary records. Scope must be examined alongside sensitivity, abuse potential, and obligations.

### 2.3. Analyzing dependencies and cascading effects

Consequences frequently propagate through dependency relationships. Example:

\`\`\`mermaid
flowchart TD
    A[Identity platform incident] --> B[Users cannot log in]
    A --> C[Service accounts cannot authenticate]
    B --> D[CRM and customer portal disrupted]
    C --> E[Order sync and payments fail]
    D --> F[Customer care delayed]
    E --> G[Reconciliation and transaction backlog]
    F --> H[Customer impact and operational cost]
    G --> H
\`\`\`

During assessment, examine dependency chains involving identity, network, DNS, vendors, data, key personnel, and manual procedures. A system may not be the most critical asset on its own yet serve as a common dependency for multiple services.

## 3. Impact dimensions to consider

A scenario can cause multiple types of consequences. Organizations should use dimensions tailored to their operations and obligations, rather than forcing every consequence into a single financial criterion.

### 3.1. Financial impact

Financial impact includes direct losses and incurred costs:

- Lost revenue, transactions, or business opportunities.
- Investigation, response, recovery, and external specialist costs.
- Equipment, software, or service replacement costs.
- Compensation, refunds, service credits, or customer support.
- Legal, consulting, audit, and notification expenses.
- Overtime, manual processing, or temporary staffing costs.
- Fines or financial obligations where applicable grounds exist.

When estimating, specify the timeframe, currency, data sources, and assumptions. Costs should not be double-counted across categories, nor should every potential fine be treated as certain to occur. Where quantification is not yet possible, record an estimated range or qualitative level and state the rationale.

### 3.2. Operational and service impact

This dimension assesses the organization's ability to continue delivering products, services, or executing processes:

- Disruption duration and degree of service degradation.
- Volume of backlogged transactions, requests, or processes.
- Manual processing capacity and limitations of contingency plans.
- Degree of impact on other units or locations.
- Time needed to restore normal operations.
- Impact on delivery milestones, payments, production, or service commitments.

Disruption duration must be evaluated by timing. One hour of downtime overnight can carry a different impact from one hour during peak hours or financial close.

### 3.3. Impact on confidentiality, integrity, and availability

The three core attributes of information security help describe types of harm:

| Attribute | Question | Example Consequences |
| --- | --- | --- |
| Confidentiality | Is information viewed, disclosed, or used by unauthorized parties? | Exposure of customer data, trade secrets, or credentials. |
| Integrity | Is information or a system altered, destroyed, or falsified without authorization? | Balances, transaction records, or configurations modified erroneously. |
| Availability | Can authorized parties access and use information/services when needed? | Payment service unavailable or data unretrievable. |

A single scenario can simultaneously affect multiple attributes. For instance, ransomware can block access to data (availability), destroy or encrypt data (integrity/availability), and also steal data beforehand (confidentiality). Each consequence must be evaluated separately.

### 3.4. Privacy and individual impact

When personal data is exposed, lost, altered, or misused, consequences may include:

- Individuals subjected to fraud, impersonation, or account takeover.
- Disclosure of private or sensitive information.
- Discrimination, harm to rights, or effects on personal safety.
- Loss of control over data or loss of trust.
- Obligations to support, notify, investigate, and handle data subject requests.

Impact must consider data types, number of affected people, identifiability, sensitivity, combinability with other sources, and plausible harm to each group of individuals. Record count is not the sole criterion.

### 3.5. Legal, regulatory, and contractual impact

An event may cause the organization to fall short of statutory, industry regulatory, contractual, or customer commitments. Determine:

- Which obligations apply to the relevant activity and data types?
- Are there notification deadlines or evidence retention requirements?
- Is there risk of disputes, claims, inspections, or enforcement actions?
- Do contracts stipulate service levels, security, indemnification, or audit rights?
- Are there obligations toward regulators, customers, or partners?

Assessments must consult legal and compliance. One should not unilaterally assert that an event definitely violates the law or definitely incurs a fine without grounds regarding scope, obligations, and facts.

### 3.6. Reputational and trust impact

Reputation concerns the degree of trust among customers, partners, employees, investors, and the community. Factors may include:

- Sensitivity of the event and affected stakeholder groups.
- Likelihood of public disclosure or spread of information.
- Organizational transparency and response speed.
- Incident history and potential for recurrence.
- Effect on brand promises or service quality.
- Likelihood of customer churn or reduced partner cooperation.

Reputation is difficult to quantify directly. Indicators such as complaint volume, customer churn rate, survey feedback, or media impact may be used, provided assumptions are stated and causation is not inferred solely from correlation.

### 3.7. Strategic impact

An event can affect long-term objectives, competitiveness, expansion plans, partnerships, or core capabilities. For instance, losing control over critical technology can delay a transformation program; exposing source code or design secrets can erode competitive advantage.

Strategic impact often does not appear immediately in incident-handling expenses. Examine duration of effect, ability to recover market position, and foregone business options.

### 3.8. Human safety and environmental impact

For control systems, medical devices, transportation, energy, or physical facilities, technology and information failures can directly affect health, life, or the environment. Organizations must consider:

- Risk of injury or loss of safety.
- Potential to corrupt data supporting critical decisions.
- Degree of environmental or community impact.
- Ability to isolate, fail safely, and recover.

If human safety could be affected, this dimension must be evaluated separately and may require priority criteria above other composite scores.

## 4. Building an impact rating scale

Rating scales must help multiple assessors rate consistently. A 5-level scale is often easy to apply, though labels and thresholds must be defined by the organization according to its size, industry, and risk appetite.

### 4.1. Example general impact scale

| Level | Label | General Description |
| --- | --- | --- |
| 1 | Negligible | Very small, localized effect, handled through routine daily operations; no significant impact on objectives or stakeholders. |
| 2 | Minor | Limited disruption or loss; unit can resolve in a short time with existing resources; primary obligations remain met. |
| 3 | Moderate | Clear impact on a process or customer group; requires cross-unit coordination, incurs costs or backlogs; may require management reporting. |
| 4 | Major | Significant impact on critical services, multiple units, or customer groups; requires senior coordination, risks breaching commitments or obligations. |
| 5 | Severe | Widespread or prolonged impact threatening vital objectives, many individuals' rights, human safety, or the organization's viability/operations. |

This is a framework description. Using only words like "minor," "moderate," and "major" without examples or thresholds leads assessors to assign different scores. Organizations should add quantitative and qualitative criteria for each dimension.

### 4.2. Example criteria by outage duration

| Impact Level | Reference Service Outage Duration | Description |
| --- | --- | --- |
| 1 | Under 15 minutes | No significant impact on users or handled automatically. |
| 2 | 15 minutes to under 1 hour | A small group affected; simple workarounds exist. |
| 3 | 1 hour to under 4 hours | A business process is degraded; coordinated handling needed. |
| 4 | 4 hours to under 1 day | Critical service disrupted; substantial backlog or commitment breach plausible. |
| 5 | 1 day or more | Vital service suffers prolonged disruption or severe impact on objectives. |

These thresholds are examples only to illustrate how to make a scale concrete. A payment system, healthcare service, or test system will have different outage tolerances. The same time table should not be applied across all assets.

### 4.3. Example criteria by data scope

| Impact Level | Reference Data Scope | Factors to Consider |
| --- | --- | --- |
| 1 | No sensitive data or synthetic test data only | Re-identifiability and actual exposure level. |
| 2 | Small number of low-sensitivity internal records | Intended use and potential to cause effect. |
| 3 | A group of customer or employee records with identifying info | Data field types, affected group, and misuse potential. |
| 4 | Many records or sensitive data, credentials, financial data | Harm potential, obligations, and affected scope. |
| 5 | Widespread data, highly sensitive data, or info capable of severe harm | Number of people, sensitivity, personal consequences, and enterprise-wide impact. |

A single record-count threshold should not classify all data types. A small number of privileged credentials can cause immense impact; a large dataset properly anonymized may carry different risks.

### 4.4. Building context-specific criteria

To build an appropriate scale, an organization should:

1. Identify objectives, services, and assets needing protection.
2. Identify relevant impact dimensions.
3. Collect incident examples, service requirements, obligations, and loss data.
4. Draft descriptions for each level across each dimension.
5. Set thresholds for duration, scope, cost, or effect where suitable data exists.
6. Pilot on real scenarios and compare results across assessors.
7. Refine definitions, approve, and publish the methodology.
8. Review when business models, data, or obligations change.

## 5. Qualitative and quantitative assessment

Organizations can evaluate impact using qualitative judgment, quantitative metrics, or a combination of both.

### 5.1. Qualitative assessment

Qualitative assessment uses descriptions and rating levels to classify consequences. This method is useful when loss data is incomplete, scenarios are hard to quantify, or multi-dimensional assessment is needed.

Advantages:

- Easy to deploy and explain.
- Can account for non-financial impacts such as privacy, reputation, and safety.
- Suitable for novel scenarios or scarce historical data.

Limitations:

- Susceptible to subjective judgment.
- Different units may interpret "major" differently.
- Hard to compare if definitions and examples are inconsistent.

To improve consistency, use criteria-backed descriptions, reference examples, evidence guidance, and a review process for divergent ratings.

### 5.2. Quantitative assessment

Quantitative assessment uses data and models to estimate consequences in numbers, value ranges, or durations. Examples:

- Revenue lost per hour of service outage.
- Recovery and investigation costs.
- Number of backlogged transactions.
- Number of records or individuals affected.
- Time needed to restore operations.
- Replacement, contractor, or overtime costs.
- Expected loss under a specific scenario.

For example, if a service generates an average of 120 million VND per hour and is disrupted for 3 hours, gross revenue at risk is 360 million VND. This is not yet total net loss: some transactions may be recovered after restoration, alongside support, refund, and recovery costs. Observed figures, estimates, and assumptions must be kept separate.

The advantage of quantitative assessment is supporting cost comparison, budgeting, and option analysis. Limitations include reliance on data, models, and assumptions; impacts like trust, privacy, or human safety may not convert reliably into money.

### 5.3. Range estimation and uncertainty

When an exact value cannot be determined, a low–base–high range may be used:

| Scenario | Estimated Direct Handling Cost | Assumptions |
| --- | ---: | --- |
| Low | 200–300 million VND | Small impact scope, rapid recovery, no major replacements |
| Base | 300–600 million VND | Requires investigation, customer support, and overtime |
| High | 600 million–1 billion VND | Prolonged outage, extended recovery, and external consulting |

The figures above merely illustrate range presentation, not industry benchmarks. Reports must state data sources, pricing period, cost scope, and unknowns. The midpoint of a range should not be used without a probabilistic basis.

## 6. Scenario-based impact assessment

Impact must be tied to a structured risk scenario. A scenario describes causes or conditions, events, assets, and consequences. If impact is scored merely against a generic risk name, assessors may envision different consequences.

### 6.1. Scenario structure

A template can be used:

**Due to [cause/condition], [event] may occur to [asset/service], leading to [specific consequences] within [scope/timeframe].**

Example:

> Because cloud administrator accounts lack strong authentication and logs are not centrally monitored, an attacker could compromise admin privileges, access the customer data repository, and disrupt the sales application, leading to data exposure, transaction backlogs, and recovery costs.

This scenario identifies the accounts, platform, data, service, and consequence dimensions. The assessment team can estimate impact separately for data exposure, disruption, and cost.

### 6.2. Selecting plausible scenarios

Scenarios must be concrete enough to evaluate and realistic enough to support decisions. Two extremes must be avoided:

- Overly mild scenarios that omit dependencies or plausible consequences.
- Unfounded extreme scenarios that stack multiple rare assumptions and produce unhelpful numbers.

A severe but plausible scenario should be examined when evaluating critical services. This scenario must be grounded in architecture, threats, weaknesses, similar incidents, or expert analysis. In certain domains, organizations may add extreme scenarios to test resilience, yet must clearly distinguish stress testing from routine risk assessment.

### 6.3. Determining timeframes

Impact depends on time. An event may cause minor consequences over a few minutes yet become huge if it lasts a day. Determine:

- Time elapsed from occurrence to detection.
- Time before consequences begin escalating significantly.
- Duration of disruption or loss of control.
- Time needed to restore services and data.
- Time needed to clear backlogs and return to normal operations.

RTO (Recovery Time Objective) is the target recovery time; RPO (Recovery Point Objective) is the target data recovery point. These two metrics help understand disruption and data-loss consequences, but do not replace the full impact assessment.

### 6.4. Considering both direct and indirect consequences

Direct consequences arise immediately from the event, such as loss of access or data exposure. Indirect consequences may emerge later, such as complaints, investigations, customer attrition, delivery delays, or rebuilding costs.

For example, a payment system failure directly causes failed transactions; indirect consequences may include canceled orders, customers switching to competitors, and staff performing manual reconciliations. Avoid double-counting the same loss across multiple categories.

## 7. Combining multiple impact dimensions

A scenario may have a moderate financial score yet very high privacy impact. Averaging dimensions can mask severe consequences in the composite result.

### 7.1. Multi-dimensional impact profile

Each dimension should be recorded separately before reaching an overall conclusion:

| Dimension | Illustrative Score | Basis |
| --- | ---: | --- |
| Financial | 3 - Moderate | Response costs and affected revenue at manageable levels |
| Operational | 4 - Major | Critical service disrupted for multiple hours |
| Data confidentiality | 5 - Severe | Potential widespread exposure of sensitive data |
| Privacy | 5 - Severe | Many individuals could face information misuse risks |
| Legal/compliance | 4 - Major | Notification and investigation obligations may arise |
| Reputation | 4 - Major | Customer trust may decline significantly |

These scores are illustrative. The aggregation rule must follow the organization's approved methodology.

### 7.2. Choosing an aggregation rule

Approaches an organization may use:

- **Maximum level:** take the highest-impact dimension as the overall level. This easily ensures severe consequences are not obscured.
- **Override / priority rules:** apply mandatory thresholds for certain dimensions such as human safety, highly sensitive data, or vital services.
- **Weighted composite score:** use approved weights reflecting dimension importance, while still requiring blocking thresholds for severe consequences.
- **Unaggregated multi-dimensional reporting:** preserve per-dimension scores and let decision-makers view the full profile.

No single rule fits every organization. If using averages or weights, explain the rationale, how weights are determined, and when trade-offs across dimensions are prohibited.

### 7.3. Avoiding offsetting severe consequences

For example, a scenario has financial impact level 2, operational level 2, yet human safety level 5. Averaging would pull overall impact downward. Organizations must stipulate that any dimension exceeding a severe threshold triggers the corresponding rating or reporting level, even if other dimensions are low.

Similarly, privacy impacts or legal obligations may need separate reporting rather than full conversion into monetary costs. This rule ensures approvers see consequences that cannot be offset by financial gains.

## 8. Inherent impact and residual impact

In some methodologies, organizations distinguish inherent impact and residual impact to understand how controls can reduce consequences.

**Inherent impact** is the consequence level of the scenario before accounting for the effectiveness of controls designed to limit impact. It reflects the scenario's potential severity in the context of assets and objectives.

**Residual impact** is the expected consequence level after accounting for controls capable of limiting the scope or severity of harm, such as system segmentation, isolated backups, encryption, recovery mechanisms, or response procedures.

Not every control reduces impact. One control may primarily reduce likelihood, such as MFA making account takeover harder. Another control may reduce impact, such as isolated backups limiting service outage duration. Many controls influence both factors.

When determining residual impact, check:

- Does the control genuinely limit consequences in the scenario?
- Are scope and coverage sufficient?
- Has the control been tested and operated effectively?
- Is there a shared dependency causing multiple controls to fail together?
- Do recovery outcomes meet approved targets?

Impact must not be reduced simply because the organization purchased a tool or wrote a procedure. Evidence is needed showing the control can and actually does limit consequences. Where evidence is absent, explicitly state assumptions and uncertainty.

### Example of a control reducing impact

A data-encryption incident on a service can cause a long outage if online backups in the same administrative domain are also affected. When the organization maintains immutable backups, segregates administrative privileges, and has tested recovery, outage duration and data loss scope can decrease. This control does not necessarily reduce the likelihood of being attacked, yet can reduce consequences when the event occurs.

## 9. Distinguishing impact assessment from Business Impact Analysis

Impact assessment in risk management and Business Impact Analysis (BIA) are related yet serve different purposes.

| Item | Impact in Risk Assessment | BIA |
| --- | --- | --- |
| Primary question | If a risk scenario occurs, what are the consequences and how severe are they? | If operations are disrupted, which activities are critical, how do consequences grow over time, and when must restoration occur? |
| Starting point | Specific risk scenario | Products, services, processes, and operations |
| Focus | Consequences of an event or scenario | Criticality, dependencies, and continuity/recovery needs |
| Output | Impact levels by dimension, assumptions, and rationale | Recovery priorities, RTO, RPO, resources, and dependencies |
| Usage | Rate risk levels and select response options | Design business continuity and recovery plans |

BIA can supply highly useful data for impact assessment, especially regarding outage duration, critical processes, dependencies, and backlog levels. However, information security risk impact can also involve data exposure, unauthorized modification, privacy, fraud, or obligations that a disruption-focused BIA may not fully cover.

## 10. Process for determining impact

A practical process may include the following steps:

1. **Confirm the scenario:** describe causes, events, assets, and plausible consequences.
2. **Identify objectives and stakeholders:** clarify affected services, data, individuals, partners, and obligations.
3. **Define scope:** count of systems, records, users, locations, and dependencies.
4. **Select impact dimensions:** financial, operational, data, privacy, legal, reputational, strategic, and safety.
5. **Estimate severity:** use qualitative criteria, quantitative data, or a combination.
6. **Determine timing:** examine timing, duration, rate of consequence escalation, and recovery capability.
7. **Analyze dependencies:** identify cascading effects, cumulative impacts, and common failure points.
8. **Examine controls:** evaluate which controls reduce likelihood and which limit consequences.
9. **Aggregate impact:** apply the approved aggregation rule or preserve a multi-dimensional profile per methodology.
10. **Record assumptions and confidence:** state verified data, estimates, and missing information.
11. **Review with owners:** asset, process, data, and risk owners confirm scope and impact.
12. **Update records:** log results into the risk register and proceed to combine with likelihood, compare against appetite, and select responses.

### Guiding questions during assessment

| Topic | Question |
| --- | --- |
| Assets | Which assets or services are affected? Are they critical assets? |
| Data | What data could be exposed, altered, lost, or rendered inaccessible? |
| Scope | How many records, users, customers, systems, or locations could be affected? |
| Timing | How rapidly do consequences escalate if the event persists? |
| Dependencies | Which other services depend on this component? |
| Customers | Would customers lose access, suffer harm, or need to alter behavior? |
| Obligations | Are legal, regulatory, contractual, or notification requirements affected? |
| Recovery | Within what limits can data and services be restored? |
| Controls | To what extent do existing measures actually limit consequences? |
| Evidence | What data supports the score and what remains unknown? |

## 11. Recording impact in risk records

An impact record must contain enough information for others to understand and audit how the assessment was performed. Recommended fields:

| Field | Content |
| --- | --- |
| Risk ID and name | Identifier and scenario description |
| Assets/services | Related systems, data, processes, or objectives |
| Scenario | Causes, events, and consequences |
| Scope | Counts, affected groups, locations, and dependencies |
| Impact dimensions | Financial, operational, confidentiality, integrity, availability, privacy, legal, reputational, strategic, safety |
| Per-dimension levels | Scores and corresponding descriptions |
| Overall impact | Result per the approved aggregation rule |
| Timing | Disruption duration, recovery time, and assessment period |
| Related controls | Controls reducing likelihood or impact |
| Inherent/residual impact | Levels before and after accounting for controls, if required by methodology |
| Basis | Data, reports, BIA, contracts, tests, and expert input |
| Assumptions/confidence | Verified items, estimates, and uncertainties |
| Confirmer | Asset, service, data, or risk owner |
| Assessment date | Date and methodology version used |

### Example impact record

**Risk ID:** RA-018  
**Scenario:** Because transaction data backups are not separated from the primary administrative domain, an unauthorized encryption event could render both production systems and backups inaccessible, leading to payment service outage and transaction data loss.

| Dimension | Rating | Illustrative Basis |
| --- | --- | --- |
| Operational | 5 - Severe | Payment service may remain down beyond acceptable outage duration |
| Data integrity/availability | 5 - Severe | Risk of inability to recover the most recent transaction data |
| Financial | 4 - Major | Lost revenue, recovery costs, and backlog processing |
| Customer | 4 - Major | Customers cannot complete transactions and require support |
| Legal/contractual | 3 - Moderate | Need to evaluate service level commitments and applicable obligations |
| Reputation | 4 - Major | May erode trust if outage is prolonged |

**Aggregation rule:** apply maximum level across critical dimensions; do not use averaging to lower operational and data impact levels.  
**Assumptions:** no tested isolated backup exists yet; transaction scope and recovery time require verification.  
**Follow-up assessment action:** inspect backup architecture, drill results, and recovery dependencies.

These scores and contents merely illustrate record formatting. In practice, criteria, data, and authority approved by the organization must be used.

## 12. Evidence and data sources

Impact should not rely solely on one assessor's intuition. Evidence can be gathered from:

- Asset inventories, data classifications, and architecture diagrams.
- Data flow diagrams, integrations, and service dependencies.
- BIA, RTO, RPO, and business continuity plans.
- Transaction, revenue, cost, and operational metrics.
- Incident, loss, complaint, and investigation records.
- Contracts, SLAs, statutory requirements, and notification obligations.
- Recovery test reports, security tests, and control inspections.
- Customer surveys, feedback, and service quality data.
- Input from data, process, service, legal owners, and relevant specialists.

### Assessing evidence quality

When using a source, check:

- **Relevance:** does the data match the scenario and asset under assessment?
- **Completeness:** does data scope omit copies, units, or user groups?
- **Currency:** does the data reflect current configurations, operations, and obligations?
- **Reliability:** is the source verified, traceable, and backed by an accountable owner?
- **Representativeness:** do sample figures represent the full scope or only a subset?
- **Comparability:** are measurement periods, definitions, and units consistent?

If data is incomplete, state limitations and confidence levels clearly. Avoid creating a false sense of precision by presenting multi-decimal figures when underlying data is only a rough estimate.

## 13. Aggregating, comparing, and using impact results

After determining impact, the organization combines it with likelihood per the approved methodology to rate the risk level. Results help:

- Compare against risk appetite and acceptance thresholds.
- Identify risks requiring escalation to governance levels.
- Prioritize controls, investments, and resources.
- Choose among mitigation, avoidance, transfer/sharing, or acceptance options.
- Define recovery requirements and service restoration priority order.
- Set monitoring metrics and reassessment triggers.

For example, two risks with similar likelihood yet different impact may require different priority levels. Data loss risk on a test system may be treated differently from transaction data loss risk on a vital system.

Impact scores should not serve as automated decisions. Authorized individuals must consider scenarios, evidence, mandatory obligations, uncertainty, controllability, and impact dimensions that cannot be reduced to a single score.

### Impact thresholds and reporting mechanisms

Organizations may set thresholds to trigger:

- Immediate reporting to the risk owner or service manager.
- Escalation to the CISO, executive leadership, or risk committee.
- Activation of incident response or business continuity procedures.
- Requirement for a privacy or legal impact assessment.
- Temporary suspension of operations or restriction of connectivity under defined conditions.
- Submission for decisions on resources, exceptions, or risk acceptance.

Thresholds must be approved, communicated, and linked to authority. A severe impact may require reporting even if likelihood is low or the composite risk score has not crossed a threshold.

## 14. Practical scenario: determining impact when customer data is exposed

A monitoring team discovers a customer data file shared via a link accessible to parties outside the organization. The file contains names, contact details, transaction history, and several identifying fields. How many people downloaded the file has not yet been determined.

**Step 1 — Confirm the scenario.** The response team identifies the file source, sharing permissions, link lifespan, data types, storage system, and accessible audience. The link is revoked and evidence is preserved per procedure.

**Step 2 — Determine scope.** The data owner reconciles record count, sharing duration, access logs, and copies. If logs are incomplete, state clearly that the number of potentially affected people is an estimate, not an assertion of actual downloaders.

**Step 3 — Assess privacy dimension.** Examine data field types, identifiability, combinability with other sources, and plausible harm to individuals. If the data could facilitate impersonation or phishing, impact must reflect that harm potential.

**Step 4 — Assess operational and financial dimensions.** Estimate costs of investigation, customer support, revoking access, advisory services, and process remediation. Consider resources needed to review logs and issue notifications.

**Step 5 — Assess legal and contractual aspects.** Legal/compliance determines notification obligations, deadlines, and authorities or parties requiring notice under applicable rules. Do not speculate on obligations before verifying scope.

**Step 6 — Assess reputation and trust.** Consider customer segments, sensitivity, spread potential, feedback, and incident history. Explicitly document uncertain factors.

**Step 7 — Aggregate impact.** Dimensions are recorded separately. If privacy or legal reaches a severe threshold, organizational rules may require escalation even when direct financial cost is low.

**Step 8 — Monitor and update.** As logs or investigations provide further data, scope and impact are updated. Records retain assessment versions, change rationale, and confirmers.

The scenario shows that impact assessment must distinguish records in the file, people with potential access, and people who actually accessed it. These three figures mean different things and must be reported accurately.

## 15. Common mistakes when determining impact

- **Equating impact with likelihood.** An unlikely scenario can still cause very severe consequences.
- **Assessing only financial loss.** Privacy, operations, obligations, reputation, and safety may outweigh direct costs.
- **Scoring by asset name.** Assess the scenario and affected objectives, not merely a "critical system" label.
- **Failing to define scope and timeframe.** Lacking counts, duration, and dependencies leaves impact scores ungrounded.
- **Ignoring cascading consequences.** An incident in one component can disrupt multiple dependent services.
- **Averaging away severe consequences.** A very high impact dimension can be masked by low dimensions.
- **Using false precision.** Estimates require ranges, assumptions, and confidence levels.
- **Reducing impact based on paper controls.** Reduce only when grounds show the control genuinely limits consequences.
- **Treating BIA as a complete substitute for impact assessment.** BIA supports outage analysis but does not cover all information security consequences.
- **Failing to update when new data arrives.** Initial impact may change after investigation, scope verification, or dependency changes.
- **Failing to record rationale and confirmers.** Scores cannot be explained or audited.
- **Letting scores decide in place of people.** Decisions must weigh obligations, appetite, uncertainty, and authority.

## 16. Self-check on impact assessment quality

When reviewing an impact assessment, ask:

1. Does the risk scenario clearly state causes, events, assets, and consequences?
2. Have affected subjects, scope, and objectives been defined?
3. Were financial, operational, data, privacy, legal, reputational, strategic, and safety dimensions adequately considered?
4. Were affected scope, duration, and consequence escalation speed evaluated?
5. Were dependencies and cascading effects examined?
6. Was impact assessed separately from likelihood?
7. Do rating scales have clear criteria suited to the asset/service context?
8. Are data, assumptions, estimated ranges, and confidence recorded?
9. Do aggregation rules avoid masking severe consequences?
10. Do controls credited with reducing impact have evidence of effectiveness?
11. Have asset, data, service, and risk owners confirmed the assessment?
12. Are results linked to risk appetite, response options, and reporting mechanisms?

If answers are unclear, supplement data or state assessment limitations before using results as the basis for important decisions.

## Conclusion

Determining impact is the step of evaluating the severity of consequences if a risk scenario occurs. Assessment must start from affected assets, services, and objectives, then examine multiple dimensions such as financial, operational, confidentiality, integrity, availability, privacy, legal, reputational, strategic, and human safety. Scope, timing, dependencies, and direct and indirect consequences all shape impact severity.

A reliable result separates impact from likelihood, uses criteria-backed rating scales, records evidence and assumptions, evaluates control effectiveness, and prevents composite scores from masking severe consequences. When linked to risk appetite, authority, and response options, impact helps the organization prioritize asset protection, sustain services, and justify decisions on clear grounds.
