# Impact scale

In information security risk management, a single event can affect multiple objectives simultaneously: data is exposed, records are altered inaccurately, services go down, legal obligations go unmet, or customers lose trust. To compare situations and prioritize resources, an organization needs a consistent way to express the degree of impact. An **impact scale** provides qualitative levels with clear descriptions and criteria so assessors can determine the consequences of a risk scenario.

A scale is only useful when each level ties to real effects on the organization's objectives and context. Labels like “low”, “medium”, or “high” without criteria will cause two assessors evaluating the same situation to produce different results. This lesson presents how to design, calibrate, and use an impact scale in information security risk assessment, while showing how to document rationales so decisions can be explained and audited.

## 1. What is impact and what question does it answer?

**Impact** describes the extent to which the consequences of an event affect the organization's objectives, obligations, or operations. Impact can arise across multiple dimensions such as finance, operations, information security, privacy, compliance, human safety, reputation, and strategy.

When scoring impact, assessors need to answer: **If the event in the scenario occurs, how severe could the consequences be for the organization and stakeholders?** This question differs from the question of likelihood. A very unlikely event can still have a massive impact; a frequent event may cause only minor disruption.

Examples:

- An employee account locked for 10 minutes may cause minor disruption to one individual.
- A compromised shared administrator account may allow configuration changes across multiple systems and widespread data exposure.
- A corrupted data record may cause a specific transaction to be processed erroneously; if that data is synchronized across multiple systems, the consequences can spread widely and become hard to remediate.

The event name does not dictate the impact score. Assessors must consider affected assets and objectives, scope, duration, data sensitivity, recovery capability, relevant obligations, and direct or indirect consequences.

## 2. Distinguishing impact from likelihood and risk level

In the risk assessment process, impact is one component of the risk level. These concepts must be kept distinct:

| Concept | Meaning | Key question |
|---|---|---|
| Risk event | Event that may occur | What could happen? |
| Consequence | Outcome arising from the event | After the event, what is altered or lost? |
| Impact | Severity of the consequence on objectives | How severely does the consequence affect objectives? |
| Likelihood | Degree to which the event may occur within a defined timeframe and conditions | How probable is the event to occur? |
| Risk level | Priority level determined from impact, likelihood, and the organization's assessment rules | At what level must this risk be prioritized and managed? |

A qualitative matrix typically combines likelihood scores with impact scores to derive a risk level. The rule can be expressed by multiplication or an intersection table, but the result is merely a classification convention for prioritization. Qualitative levels are typically ordinal scales; the gap between “low” and “medium” is not necessarily equal to the gap between “high” and “very high”. Therefore, multiplying ordinal scores should not be treated as an exact mathematical measurement.

For example, if two scenarios both have impact level 5 but likelihoods of “rare” and “likely” respectively, the overall risk levels may differ. However, their impact level remains 5 because the severity of consequences if they occur is comparable.

## 3. Impact dimensions to consider

A good impact scale must reflect the organization's important objectives. In information security risk management, one should not consider only direct costs or system downtime.

| Impact dimension | Aspects to consider | Example |
|---|---|---|
| Confidentiality | Information disclosed or accessed by unauthorized parties; sensitivity, volume, and data subject groups | Customer records shared publicly |
| Integrity | Data or configurations altered, deleted, or distorted; ability to detect and restore accuracy | Account balances modified without authorization |
| Availability | Services, data, or functions unusable; scope and duration of disruption | Transaction portal goes down during peak hours |
| Privacy | Personal data processed beyond purpose, loss of control, or infringement of data subject rights | Identity records accessed outside permitted scope |
| Legal and compliance | Breach of statutory obligations, industry regulations, contracts, or audit requirements | Failure to report an incident within applicable deadlines |
| Operational | Processes halted, reduced productivity, manual workarounds, or backlogs | Support department unable to intake requests |
| Financial | Lost revenue, response, remediation, compensation, fines, or emergency investment costs | Hiring external specialists to investigate and recover data |
| Reputation and trust | Customers, partners, staff, or the public altering their level of trust | Customers stop using the service after a data leak |
| Human safety | Risk of harm to health or safety due to systems providing inaccurate information or control | Medical system displays incorrect lab results |
| Strategic | Ability to achieve long-term goals, launch products, maintain advantage, or access markets | Digital transformation project halted for an extended period |

Not every organization needs to score every dimension for every risk. Select dimensions fitting the asset type, service, industry, and objectives. For healthcare systems, human safety may be a critical criterion; for payment platforms, transaction integrity and availability may play an especially major role.

## 4. Principles for designing an impact scale

### 4.1. Tie score levels to meaningful objectives and thresholds

Each level must describe consequences for specific operations or obligations. For example, “level 4 – major” should be explained by indicators such as disruption of a critical service exceeding recovery objectives, exposure of sensitive data belonging to many customers, or triggering notification obligations and large-scale investigation. Writing only “severe effect” does not help assessors distinguish level 3 from level 4.

### 4.2. Use a sufficient number of levels

A 4- or 5-level scale is usually sufficient to distinguish grades supporting decisions. Too few levels may lump distinct situations together; too many levels easily create an illusion of precision while being difficult to apply consistently. The organization should choose the number of levels matching its data collection capability and escalation needs.

### 4.3. Progressive and non-overlapping descriptions

Levels need a clear progression from negligible consequences to the most severe consequences within the assessment scope. Avoid descriptions that allow the same situation to fit multiple levels without a tie-breaking rule. Quantitative thresholds, qualitative conditions, or a combination of both can be used.

### 4.4. Use multiple criteria with an aggregation rule

One event can affect multiple dimensions. The organization must specify the aggregation rule: taking the most severe dimension, applying mandatory thresholds per dimension, or using an approved weighted model. If averaging is used, ensure a particularly severe consequence is not masked by several low-scoring dimensions.

### 4.5. Align with organizational context and capacity

Financial thresholds, affected user counts, disruption durations, and data sensitivity levels must reflect the organization's scale, industry, obligations, and recovery capacity. A revenue threshold appropriate for a large enterprise may not fit a small business. There is no single set of numeric thresholds for every organization.

### 4.6. Explainable and verifiable

Raters need to state the facts, assumptions, and evidence sources leading to the score. If relying solely on expert opinion, record the assessor, basis of judgment, and uncertainty level. Results must be clear enough for others to review.

## 5. Example of a 5-level qualitative impact scale

The table below is an illustrative framework. Organizations must tailor thresholds to their objectives, scale, obligations, and operating context before official use.

| Score | Level label | General description |
|---:|---|---|
| 1 | Negligible | Very minor impact, confined to an individual or secondary function; handled through routine operations; no significant effect on objectives or obligations |
| 2 | Minor | Localized, short-duration impact; can be handled with unit resources; little or no impact on customers and critical commitments |
| 3 | Moderate | Clear impact on a process or user group; requires cross-department coordination; may incur costs, backlogs, or limited breaches of service targets |
| 4 | Major | Impact on critical services or data, multiple units or customer groups; requires organization-level coordination; may trigger notification obligations, investigation, substantial remediation, or prolonged disruption |
| 5 | Severe / Catastrophic | Threatens critical objectives, causing widespread or prolonged consequences; may severely affect human safety, rights of many data subjects, operational continuity, legal obligations, or survival of the organization |

Labels should not be applied mechanically. An event can have a level 5 impact on human safety even with small technical scope. Conversely, a large number of minor events does not automatically add up to level 5 impact if cumulative consequences do not meet severe criteria. Each scenario and evidence-based impact scope must be assessed individually.

## 6. Example criteria by impact dimension

To increase consistency, an organization can establish detailed criteria tables for important dimensions. The tables below illustrate how to build descriptions for four common dimensions in information security.

### 6.1. Confidentiality and privacy

| Score | Example criteria |
|---:|---|
| 1 | Public information or non-sensitive test data exposed within very small scope; no data subjects affected |
| 2 | Small amount of low-sensitivity internal information accessed with wrong permissions; can be revoked quickly and confirmed not widely disseminated |
| 3 | Important internal data or personal data of limited scope accessed without authorization; requires investigation, internal notification, or addressing rights of affected individuals |
| 4 | Sensitive data or personal data of many subjects disclosed; triggers assessment/notification obligations, in-depth investigation, or significant impact on customers |
| 5 | Highly sensitive data or massive volumes of data exposed on a wide scale; severe consequences for many subjects, major legal obligations, or prolonged loss of control |

### 6.2. Data integrity

| Score | Example criteria |
|---:|---|
| 1 | Minor discrepancy, easy to detect and fix; does not affect decisions or transactions |
| 2 | Some low-importance records erroneous; can be restored from trusted sources without significant disruption |
| 3 | Data for a process or customer group erroneous; requires reconciliation and correction of many records, potentially slowing processing |
| 4 | Critical data modified or deleted on a large scale; affects transactions, reporting, or decisions; complex recovery |
| 5 | Integrity of core data cannot be determined or reliably restored; critical decisions may be distorted and operations must halt or be rebuilt |

### 6.3. Availability and operations

| Score | Example criteria |
|---:|---|
| 1 | Very brief disruption to a secondary function; users can continue work normally |
| 2 | A non-critical function disrupted briefly; manual workaround or simple restart |
| 3 | A process or user group affected; backlog requires clearing; recovery time approaches or exceeds internal targets within limited scope |
| 4 | Critical service significantly disrupted or multiple units affected; recovery targets/SLAs breached; organization-level incident coordination required |
| 5 | Multiple critical services down for an extended period or unrecoverable within tolerable limits; core operations threatened |

### 6.4. Legal, financial, and reputational

| Score | Example criteria |
|---:|---|
| 1 | No legal obligations or significant costs arise; no negative external reaction |
| 2 | Minor handling costs within unit budget; may require internal explanation or process adjustment |
| 3 | Significant remediation cost and time at unit level; complaints received or communication required with some customers/partners |
| 4 | Likely to trigger notification obligations, investigation, or sanctions; major costs; affects trust of a significant customer or partner group |
| 5 | Severe or prolonged violation, major sanctions or disputes; widespread impact on brand, business capability, or ability to meet obligations |

The tables above must be tailored to actual laws and contracts. For example, whether regulators or data subjects must be notified depends on data type, scope, incident severity, and applicable rules. Assessors should not draw legal obligation conclusions on their own without confirmation from a qualified specialist function.

## 7. Selecting an impact score across multiple dimensions

A scenario can receive different scores across dimensions. For instance, an incident might disrupt service only briefly while exposing highly sensitive data. Simply averaging scores can obscure the security severity.

The organization needs to predefine one of the following aggregation methods or a controlled combination:

1. **Maximum impact:** overall impact score equals the highest score among relevant dimensions. This approach is easy to explain and avoids diluting severe consequences.
2. **Override criteria:** specific conditions automatically set a minimum or high impact level, such as risk of severe harm to humans or breach of mandatory obligations. Conditions and confirmation authority must be clearly defined.
3. **Objective-based weighting:** apply weights to dimensions if the organization has rationale, data, and approval. Verify that weighted averages do not mask a severe dimension and maintain override conditions.
4. **Scenario-based assessment:** separate distinct consequences into individual scenarios if they have different scopes, targets, or treatment measures; do not lump all consequences into one hard-to-explain score.

For many organizations, taking the maximum impact combined with override conditions is the easiest option to control. If weighting is used, document the formula, handling of missing data, and rationale for weights. Aggregation rules should not be changed between cycles without version management and impact assessment on prior results.

## 8. Impact scoring process

### Step 1: Describe the risk scenario

Clearly write the risk source, potential event, and relevant assets and services. Avoid starting with a generic label like “data leak” without stating data type, how data could be exposed, and involved systems.

### Step 2: Identify objectives and scope

Identify business objectives, obligations, services, user groups, data, and stakeholders that could be affected. Clarify organizational, geographic, temporal scope, and relevant dependencies.

### Step 3: Identify plausible consequences

List substantiated direct and indirect consequences. For example, exposed credentials can lead to unauthorized access; unauthorized access can lead to data copying, configuration changes, or service disruption. Do not assume every consequence is certain to occur; state the necessary conditions for each branch.

### Step 4: Select relevant impact dimensions

Consider confidentiality, integrity, availability, privacy, compliance, operations, finance, reputation, human safety, and strategy. Select only relevant dimensions, but do not omit dimensions mandatory under industry or obligations.

### Step 5: Match against criteria and evidence

Compare each consequence with organization-approved level 1–5 descriptions. Use data such as record counts, user counts, downtime duration, recovery time, costs, service level commitments, data classification, and legal requirements. Where figures are lacking, state assumptions and uncertainty.

### Step 6: Assign scores by dimension

Record score and rationale for each dimension. If multiple consequences fall within the same dimension, consider the most severe substantiated consequence in the scenario. Avoid stacking overlapping consequences or double-counting one impact.

### Step 7: Aggregate impact

Apply the approved maximum, override, or weighting rule. State clearly the overall score, the driving dimension, and rationale. If dimensions have differing uncertainty levels, note that in the record.

### Step 8: Independent review and alignment

Risk owner, information security, and relevant specialists review the rationale. For major legal, privacy, human safety, or financial impacts, input from authorized specialist functions is required. Score disagreements must be recorded and resolved per process.

### Step 9: Save results and link to risk assessment

Store overall impact score, per-dimension scores, assumptions, evidence, assessor, assessment date, and scale version. Then combine with likelihood per the risk matrix to determine priority level and select responses.

## 9. Practical example: accidental sharing of customer data

An operations staff member misconfigures sharing permissions on a cloud storage repository. A folder containing customer records becomes accessible to unauthorized parties for a period before detection and link revocation. The organization is assessing the impact of this scenario.

### 9.1. Defining scenario and assumptions

Illustrative assumptions:

- The folder contains identification and contact information of customers.
- Approximately 800 records are within the folder scope; it has not yet been determined whether outsiders downloaded the data.
- The misconfigured sharing permission existed for roughly 6 hours before being revoked.
- Access logs may help identify who accessed the folder, though verification requires further investigation.
- The organization has obligations to assess incidents and determine notification requirements under applicable rules and contracts.

These assumptions must be replaced with verified data once the investigation completes. The purpose of the example is to illustrate scale usage, not to assert a universal legal threshold.

### 9.2. Scoring by dimension

| Dimension | Assessment | Illustrative score | Rationale |
|---|---|---:|---|
| Confidentiality | Customer records may have been accessed by outsiders; scope involves many records | 4 | Customer data and estimated scope require investigation and access verification |
| Privacy | May affect rights of multiple data subjects | 4 | Need to assess data types, scope, and notification obligations |
| Integrity | No indication data was modified or deleted | 1 | Logs and data checks currently show no discrepancies |
| Availability | Service remains operational; no significant disruption | 1 | No service downtime recorded |
| Operational | Requires investigation, permission revocation, review, and customer support | 3 | Multiple departments must coordinate response |
| Financial | Incurs investigation, advisory, and remediation costs; insufficient data to quantify | 2–3 | Needs updating once actual costs are known |
| Reputation | May affect trust if data access or dissemination is confirmed | 3 | Severity depends on investigation findings and customer reaction |

If the aggregation rule takes the maximum level, overall impact is rated level 4 because confidentiality and privacy have the highest scores. The result does not mean it is certain all records were downloaded; the score reflects substantiated consequences of the scenario within assumed scope. Once investigation confirms exact data, accessors, and scope, the organization can update the score per the assessment change management process.

### 9.3. Distinguishing impact from likelihood

After scoring impact, the assessment team examines the probability of the event occurring within the assessment period. Factors such as default sharing permissions, frequency of configuration changes, approval mechanisms, automated checks, and detection capability can influence likelihood. They do not change the impact score unless they limit the scope or duration of consequences in the defined scenario.

Once misconfigured sharing permissions are revoked, the risk of the event continuing may decrease. However, revocation does not erase consequences already incurred while access was open. Distinguish actions reducing recurrence likelihood from evidence showing the impact scope has been contained.

## 10. Pre-control impact and residual impact

In some methodologies, organizations assess inherent risk before accounting for controls and residual risk after considering operating controls. State clearly which control assumptions are used when scoring impact.

Controls can influence impact if they genuinely reduce the scope, duration, or severity of consequences. For example:

- Network segmentation can limit the number of affected systems when one server is compromised.
- Encryption can reduce the consequence of device loss if keys are uncompromised and data is unreadable.
- Tested backups can reduce downtime and data loss severity.
- Monitoring and early alerting can enable faster detection and revocation of misconfigured sharing permissions, thereby reducing exposure scope.

Some controls primarily reduce likelihood rather than reducing consequence severity if the event still occurs. For example, phishing awareness training can reduce the chance of users disclosing passwords; if an account is still compromised and the attacker has broad access, potential impact may remain unchanged.

Do not discount impact scores by a control percentage or automatically drop one level simply because protective measures exist. Evidence is required showing the control alters scenario consequences—such as drill results, segmentation configurations, detection time, actual data scope, or recovery capability. If the organization's methodology assesses potential event impact independently of controls, retain that impact score and reflect control effectiveness in likelihood or residual risk assessment as prescribed.

## 11. Evidence and records for impact scoring

Scores require rationale so others can understand and re-evaluate them. Records should retain at minimum:

| Field | Content to record |
|---|---|
| Scenario ID and description | Risk source, event, assets, and relevant objectives |
| Assessment scope | Units, systems, data, services, user groups, and timeframe |
| Impact dimensions | Evaluated aspects and rationale for selection |
| Per-dimension scores | Score, level label, and applied criteria description |
| Overall impact | Aggregated score and aggregation rule used |
| Rationale and assumptions | Data, estimates, conditions, and information gaps |
| Evidence sources | Logs, reports, BIA, SLA, data classification, contracts, or expert judgment |
| Controls considered | Which controls affect consequence scope or duration; evidence of effectiveness |
| Assessor and approver | Roles, units, assessment date, and confirming authority |
| Scale version | Criteria version in effect at time of assessment |

Evidence sources may include:

- Asset inventories, data classifications, and data flow diagrams.
- Business Impact Analysis (BIA), RTO/RPO targets, and SLA commitments.
- Access logs, monitoring, configurations, incident reports, and investigation findings.
- Contracts, legal requirements, notification obligations, and customer clauses.
- Cost figures, handling times, and counts of affected users or records.
- Recovery test results, response drills, and control assessments.

When evidence is incomplete, document what is unknown and next verification steps. Provisional score ranges or precautionary levels may be used per approved rules, but must be marked as preliminary assessments with an update deadline.

## 12. Calibrating and maintaining the scale

A scale loses consistency if each unit independently interprets or changes thresholds without coordination. Organizations should manage the scale as part of risk management methodology.

### 12.1. Calibrating before rollout

Select a representative set of scenarios, such as identity service outage, personal data leak, payment data corruption, ransomware, and vendor loss. Have teams assess them independently using the same scale. Compare results, identify which levels cause disagreement, and refine descriptions for clarity.

### 12.2. Guiding assessors

Train on distinguishing events, consequences, impact, and likelihood; selecting impact dimensions; using criteria; recording assumptions and evidence; and handling borderline cases between two levels. Provide agreed examples as reference benchmarks.

### 12.3. Reviewing differences across units

Periodically select records for re-scoring or cross-department discussion. If the same type of consequence receives different scores, determine whether the cause is differing context, differing data, or insufficiently clear criteria. Do not force units with different contexts to use an unsuitable threshold solely for superficial uniformity.

### 12.4. Updating when context changes

Review the scale when strategy, scale, data types, legal obligations, service criticality, or recovery capability change. When revising criteria, record version, effective date, reason, approver, and effect on comparability with prior assessments.

### 12.5. Monitoring application quality

Track the percentage of records with documented scoring rationale, percentage requiring re-scoring, degree of cross-unit variance, frequency of score changes after additional evidence, and review completion times. These metrics help identify methodological issues; they should not be used alone to evaluate individual performance.

## 13. Roles and responsibilities

| Role | Responsibility in impact scoring |
|---|---|
| Risk owner | Describes scenario, provides context, confirms affected objectives, and is accountable for assessment within scope |
| Information security function | Analyzes technical consequences, data, access rights, propagation potential, and control effectiveness |
| Service/data owner | Confirms criticality, data scope, user impact, and service objectives |
| Risk management | Maintains methodology, guides scoring, checks consistency, and consolidates results |
| Legal/compliance/privacy | Advises on obligations, sensitivity levels, and legal or data subject rights consequences |
| Finance/operations/specialist HR | Provides cost data, downtime duration, recovery capacity, or personnel impacts |
| Approval authority per delegation | Confirms critical outcomes, resolves disagreements, and ensures decisions match authority |

Assessors must declare missing data or conflicts of interest. For scenarios with exceptionally severe consequences, independent validation from appropriate specialists should be obtained rather than letting one individual decide the entire score alone.

## 14. Common mistakes

- **Scoring by gut feeling:** assigning “high” because the event sounds frightening without checking criteria and specific consequences.
- **Confusing impact with likelihood:** a rare event does not mean low impact; occurrence probability must be scored separately.
- **Scoring by event name:** “Ransomware” or “data leak” does not dictate the score. Consider systems, data, scope, and recovery capability in the scenario.
- **Considering financial impact only:** risks overlooking privacy, human safety, compliance, integrity, and customer trust.
- **Using unsuitable thresholds:** copying monetary figures, record counts, or downtime durations from another organization without considering one's own scale and obligations.
- **Averaging away severe consequences:** one dimension with very large impact can be masked by several low dimensions without a proper aggregation rule.
- **Automatically reducing impact due to controls:** lowering scores without evidence that controls genuinely limit consequences.
- **Treating assumptions as facts:** unverified estimates must be flagged and updated when new information arrives.
- **Double-counting consequences:** a single loss described under multiple labels can be added multiple times and distort the aggregated level.
- **Failing to manage versions:** changing the scale without recording effective dates makes cross-period results hard to compare.
- **Omitting rationale:** storing only numbers without justification makes decisions hard to explain and audit.

## 15. Self-check exercise

An organization operates an HR records service on a cloud platform. A support account is compromised and an attacker downloads a file containing contact details, employee IDs, and salary data for 120 employees. The service is not disrupted; the organization detects the incident after 2 hours and revokes access. There is no evidence that data was modified.

Perform the following:

1. Identify the relevant impact dimensions.
2. Assign impact scores per dimension using the illustrative 5-level scale in the lesson.
3. Choose an aggregation rule and explain overall impact.
4. List at least three pieces of evidence to verify before finalizing the score.
5. State what information could change the impact score after investigation.

**Suggested answer:**

- Confidentiality and privacy are the two primary dimensions because salary data and HR information were downloaded via a compromised account. Operational impact may be low to moderate due to investigation and employee support needs; availability is low since the service remained up; integrity is provisionally low if there are no signs of modification.
- Using illustrative criteria, confidentiality/privacy may be level 3 or 4 depending on salary data classification, scope of affected individuals, dissemination likelihood, and applicable obligations. Explain the rationale rather than choosing a score solely based on the count of 120.
- Under maximum impact, the overall score in the example may be 4 when the data is deemed sensitive and consequences meet level 4 criteria. If data is insufficient, record a preliminary score or score range per process.
- Evidence includes download and login logs, data field inventory, HR data classification, identity and access location, duration of permission abuse, evidence of external dissemination, contracts, and legal/compliance advice.
- The score could change if additional sensitive data is discovered, more individuals are affected, data is disseminated, notification obligations apply, evidence of modification emerges, or controls successfully limited the consequence scope.

Notification obligations or sanctions cannot be concluded from the exercise description alone. Applicable rules and contracts, data types, the organization's role, and investigation findings must be checked with authorized specialist functions.

## 16. Connecting the impact scale to the risk assessment cycle

The impact scale provides a common language for assessing consequences. Results are combined with likelihood, risk appetite, and risk limits to determine priority levels; from there, the organization selects treatment, assigns owners, monitors residual risk, and re-examines when new evidence emerges.

```text
Describe risk scenario
          ↓
Identify consequences and affected objectives
          ↓
Score impact by dimension
          ↓
Aggregate impact per approved rule
          ↓
Combine with likelihood
          ↓
Determine risk level and compare with appetite
          ↓
Treat → Monitor → Re-review
```

A quality impact scale helps units assess consequences the same way, clarifies prioritization rationale, and creates decision evidence. The scale must be calibrated to organizational context, grounded in data, and version-controlled so it consistently supports information security risk management objectives.
