# Rating criteria

## Lesson objectives

After this lesson, learners will be able to:

- Explain the role of rating criteria in qualitative risk analysis.
- Build likelihood and impact scales with clear descriptions that can be applied consistently.
- Establish rules for combining rating levels to classify and prioritize risks.
- Tailor criteria to the organization's objectives, context, risk appetite, and risk tolerance.
- Apply criteria to an information security scenario and document the rationale for results.
- Recognize limitations of risk matrices and common mistakes when rating.

## 1. What are rating criteria?

In qualitative risk analysis, **rating criteria** are a pre-agreed set of rules and descriptions used to determine the likelihood level, impact level, and overall risk level of a scenario. Criteria help assessment teams apply a shared understanding when classifying risks, comparing results, and deciding priority order.

Without clear criteria, two people may examine the same incident yet arrive at different results. One person rates it “high” because the incident could expose sensitive data; another rates it “medium” because no similar incident has been recorded. Differences may arise because each person is using a different timeframe, a different level definition, or a different understanding of impact.

Rating criteria create a common language. Criteria do not automatically decide what the organization must do; results still must be compared against risk appetite, obligations, objectives, and risk acceptance authority.

A set of criteria typically defines:

- Assessment scope, context, and reference timeframe.
- Likelihood levels along with corresponding indicators and evidence.
- Impact dimensions to consider and descriptions for each level.
- How multiple impact types within the same scenario are aggregated.
- Rules for combining likelihood and impact into a risk level.
- Priority thresholds, escalation conditions, and cases requiring special review.
- How existing controls, assumptions, and data confidence are considered.

## 2. Establishing baselines before building criteria

A scale is only meaningful when placed in a specific context. Before defining levels, the organization needs to agree on several foundational elements.

### Objectives and scope

Clarify what the organization wants to protect: customer data, HR records, transactions, online services, manufacturing operations, or the ability to deliver essential services. Identify units, systems, processes, partners, and assets within scope.

One hour of disruption may only cause inconvenience for an internal reporting system, yet cause major consequences for a payment gateway or emergency dispatch system. Therefore, a single generic impact description should not be used while ignoring a service's operational role.

### Reference timeframe

Likelihood levels must be tied to a timeframe, such as one quarter or one year. “Could occur” within one month is not equivalent to “could occur” within three years. If each team chooses a different timeframe, results will be hard to compare.

The timeframe can be adjusted by assessment type, but must be clearly recorded in the file. For short-term projects, the assessment timeframe can match the deployment phase; for operating systems, the organization can use an annual assessment cycle and review upon major changes.

### Risk appetite and risk tolerance

Risk appetite expresses the types and levels of risk the organization is willing to pursue or retain to achieve objectives. Risk tolerance specifies acceptable limits within an activity or metric.

For example, an organization may have very low appetite for exposing identification data, while accepting a brief disruption to an internal reporting system. This influences how thresholds and escalation rules are constructed.

### External requirements and obligations

Criteria must reflect legal obligations, industry regulations, contractual commitments, customer requirements, and insurance terms if applicable. An event may have a modest overall score yet still require mandatory reporting or handling within strict deadlines. These requirements should be expressed as separate escalation conditions.

## 3. Building a likelihood scale

Likelihood describes how probable it is for a scenario to occur within the reference timeframe. When building a scale, describe each level using observable indicators rather than merely using “low”, “moderate”, or “high”.

Example five-level scale:

| Score | Level | Reference description within one year |
|---:|---|---|
| 1 | Rare | Could occur only under exceptional conditions; no significant direct indicators within the assessment scope. |
| 2 | Unlikely | Could occur but requires multiple conditions to coincide; few similar cases or limited signals. |
| 3 | Possible | Realistic basis for scenario occurrence; similar cases exist or favorable conditions are present. |
| 4 | Likely | Conditions leading to the event appear frequently; recurring incidents or strong indicators within relevant scope. |
| 5 | Almost certain | Expected to occur multiple times or evidence shows the event is ongoing or will occur under current conditions. |

This is an example of how to phrase descriptions, not a universal standard for every organization. Some organizations may use quantitative frequencies, such as occurrences per year, if data is sufficiently reliable. When using qualitative descriptions, specify information sources that support rating:

- Incident and near-miss history within the organization.
- Similar incidents in the industry or supply chain.
- System exposure levels, account counts, or transaction frequency.
- Threat actor motivation, capability, and opportunity.
- Prevalence of attack methods and exploitation conditions.
- Effectiveness of preventive, detective, and responsive controls.
- Upcoming changes that could alter occurrence probability.

Do not conclude likelihood is low simply because the organization has not experienced an incident. Lack of data may reflect inadequate monitoring or unreported events. Clearly document confidence level and data gaps.

## 4. Building an impact scale

Impact describes consequences if the scenario occurs. In information security, impact can relate to multiple objectives:

- **Confidentiality:** data is viewed, copied, or disclosed to unauthorized parties.
- **Integrity:** data, records, or transactions are altered, deleted, or distorted.
- **Availability:** systems or information are inaccessible when needed.
- **Legal and compliance:** breach of obligations under regulations, contracts, or commitments.
- **Operational:** processes are disrupted, delayed, or forced into manual workarounds.
- **Financial:** lost revenue, investigation, remediation, compensation, or recovery costs.
- **Reputation and trust:** customers, staff, partners, or regulators lose trust.
- **Human safety:** incidents affect health or safety because information, systems, or services are unavailable or inaccurate.

Example five-level scale:

| Score | Level | Reference description |
|---:|---|---|
| 1 | Negligible | Localized effect, quickly handled with routine resources; does not disrupt critical objectives. |
| 2 | Minor | Limited effect within a team or process; recoverable quickly, little customer impact. |
| 3 | Moderate | Significant disruption or loss in one unit; requires cross-department coordination and may affect a customer group. |
| 4 | Major | Affects critical services, multiple units, or many customers; may trigger reporting obligations and require leadership involvement. |
| 5 | Severe / Critical | Threatens critical objectives, causing widespread disruption or massive legal, financial, safety, or reputational consequences. |

Impact descriptions must be made concrete according to organizational characteristics. For instance, thresholds can be set for downtime duration, affected record counts, customer scope, financial loss levels, or reporting requirements. These numbers must be determined by the organization based on actual operations and obligations, not arbitrarily copied from an example.

### Handling multiple impact dimensions

A scenario can simultaneously affect confidentiality, integrity, and availability. For example, a compromised administrator account could expose data, alter configurations, and bring down services.

The organization must choose an aggregation rule before applying the scale. A common approach is taking the most severe impact level across relevant dimensions. Another approach is assessing each dimension separately and applying escalation thresholds for specific impact types. Do not mechanically average scores if doing so softens a very severe consequence in one dimension.

For example, if confidentiality impact is level 5, integrity is level 2, and availability is level 3, the maximum rule rates overall impact as 5. If the organization uses another rule, clearly document the rationale and calculation so teams apply it consistently.

## 5. Combining likelihood and impact into a risk level

After rating likelihood and impact, the organization can use a risk matrix to determine the overall level and priority order. The matrix helps assessment teams see combinations needing attention.

Example five-level matrix:

| Likelihood \ Impact | 1 — Negligible | 2 — Minor | 3 — Moderate | 4 — Major | 5 — Critical |
|---|---|---|---|---|---|
| 5 — Almost certain | Medium | High | High | Critical | Critical |
| 4 — Likely | Low | Medium | High | High | Critical |
| 3 — Possible | Low | Medium | Medium | High | High |
| 2 — Unlikely | Low | Low | Medium | Medium | High |
| 1 — Rare | Low | Low | Low | Low | Medium |

The matrix above is only an example of classification by combination, not a mandatory threshold. Another organization may choose tighter thresholds or add escalation rules for risks involving sensitive data, human safety, or legal obligations.

If using numeric scores 1 to 5 for each dimension, a reference score can be computed with the formula:

\[
R = L \times I
\]

Where `R` is the risk score, `L` is the likelihood score, and `I` is the impact score. For example, `L=3`, `I=4` gives `R=12`. An illustrative set of thresholds could be 1–4 Low, 5–9 Medium, 10–16 High, and 17–25 Critical. When using this calculation, the matrix and score ranges must align; the organization must verify all combinations to avoid cases where equal scores are classified differently.

Scores only support rank ordering. Levels on qualitative scales are typically ordinal; one cannot conclude a risk scoring 20 causes double the loss of a risk scoring 10. Two scenarios with the same product can also differ substantially: high likelihood with moderate impact versus low likelihood with severe impact do not necessarily require the same decision.

## 6. Priority thresholds and escalation rules

The overall risk level must link to governance actions. If a matrix only outputs low, medium, or high labels without specifying who must act, results will struggle to support decisions.

For example, an organization may specify:

| Risk level | Reference handling guidance |
|---|---|
| Low | Risk owner records and monitors in the routine cycle. |
| Medium | Risk owner reviews appropriate measures, sets deadlines, and tracks progress. |
| High | Establish treatment plan with accountable person and deadline; submit to management per policy. |
| Critical | Escalate urgently per process; authorized person considers immediate measures and decides on the relevant operation. |

This is an illustrative assignment model. Organizations must define approval levels, response timelines, and tracking mechanisms based on actual governance structure.

Beyond the overall level, **escalation criteria** should be defined. Some cases require reporting even when the overall score is low, such as:

- Signs of breaching legal or contractual obligations requiring notification.
- Sensitive data or specially protected data categories at risk of disclosure.
- Essential services that could affect human safety.
- Privileged accounts or critical systems showing signs of compromise.
- Mandatory controls not operating or evidence of an ongoing incident.
- Risk exceeding approved risk appetite or risk tolerance.

Escalation criteria prevent overall scores from masking important obligations or impacts.

## 7. Reviewing controls and distinguishing risk levels

When rating, identify which risk state is being assessed. Many methodologies distinguish:

- **Inherent risk:** risk level before accounting for the effect of controls.
- **Current risk:** risk level under current conditions, after considering operating controls.
- **Residual risk:** risk level after treatment measures have been deployed and effectiveness has been examined.

Not every organization uses all three labels; define usage in internal methodology. Crucially, do not count a planned measure as though it were already operating.

When reviewing controls, evaluate coverage scope, deployment level, compliance level, test results, and operational evidence. For instance, a policy requiring multi-factor authentication does not prove all administrator accounts have enabled the feature. If unverified, clearly state assumptions and result confidence.

Controls may reduce likelihood, impact, or both. Multi-factor authentication typically reduces the likelihood of account compromise via exposed passwords; tested backups can reduce downtime and data loss if an incident occurs. Therefore, do not assume every control reduces both dimensions.

## 8. Example of applying rating criteria

An organization uses an HR portal to store personal records and salary information. Several administrator accounts do not yet have multi-factor authentication enabled. The system has login logs, yet anomaly alerts are not continuously monitored.

### Scenario description

> An attacker could steal credentials via phishing emails and use an administrator account lacking multi-factor authentication to access the HR portal, view or download personal data and salary information, affecting data confidentiality and organizational obligations.

### Likelihood rating

The assessment team sets the timeframe to one year. Phishing email campaigns targeting staff exist, several privileged accounts lack multi-factor authentication, and anomalous login alerts are not continuously monitored. Per the scale descriptions, the team chooses level 3 — Possible. The team must retain evidence of account status, awareness drill results, or recorded alerts to support the conclusion.

### Impact rating

Unauthorized data access could affect confidentiality, trigger investigation and handling obligations, and erode employee trust. Under assumed internal criteria, the team selects level 4 — Major. If affected data or scope meets separate escalation criteria, the organization must still escalate under that rule.

### Overall rating

Using the reference calculation:

\[
R = 3 \times 4 = 12
\]

Under the assumed 10–16 range, the risk is rated High. The risk owner must build a treatment plan, submit to management, and monitor. Results must clearly state timeframe, evidence, assumptions, and rationale for choosing level 3 and level 4. If the organization uses a different matrix, labels and handling guidance may differ.

## 9. Calibrating and maintaining consistency

Criteria are only useful if teams can apply them relatively consistently. Organizations should carry out the following activities:

1. **Define in concrete language:** each level must describe indicators, timeframe, and typical examples.
2. **Use a single set of criteria:** provide the approved version to units and assign a change owner.
3. **Calibrate through sample situations:** have multiple assessors independently rate several scenarios, then discuss reasons for differences.
4. **Preserve rationale:** record data, evidence sources, assumptions, assessors, and rating justification.
5. **Review results:** check whether levels align with actual incidents, audit findings, and past decisions.
6. **Train assessors:** explain how to distinguish likelihood, impact, controls, and escalation criteria.
7. **Manage versions:** record effective dates and change history for scales, matrices, and thresholds.

If teams frequently disagree at the same level, check scale definitions and examples. Do not merely tell people to “score similarly” when criteria are insufficiently clear.

## 10. Limitations of qualitative methods and risk matrices

Qualitative analysis suits communication and screening, especially when numeric data is limited. However, results carry limitations that must be recognized:

- Results depend on assessor experience and judgment.
- Labels like “low”, “medium”, and “high” can obscure differences within the same group.
- Matrices can mislead readers into thinking scores are exact probabilities or loss values.
- Two scenarios with the same overall score may have different characteristics and treatment needs.
- Rare risks with very large consequences may be underrated if looking only at score products.
- Result quality is limited by missing, skewed, or outdated data.

To mitigate these limitations, document component scores, explain critical impacts, apply escalation criteria, and use supplementary quantitative analysis when decisions require high precision and reliable data is available.

## 11. Application exercise

A university operates a cloud-based learning management system. The system stores student records, academic grades, and teaching materials. During course registration periods, traffic spikes sharply. Several instructor accounts have broad document-sharing permissions; the system has daily backups, yet recovery testing has not been performed recently.

**Requirements:**

1. Define assessment objectives and timeframe.
2. Write one scenario affecting confidentiality or integrity and one scenario affecting availability.
3. Build a five-level likelihood scale and five-level impact scale with descriptions clear enough for others to apply.
4. Create a rating matrix and define Low, Medium, High, and Critical thresholds.
5. Specify at least two escalation criteria independent of the overall score.
6. Rate both scenarios, state evidence, and explain choices.
7. Propose how to calibrate results across assessment teams.

**Analysis hints:**

- Objectives could include protecting student records and grades, and maintaining course registration within required deadlines.
- Confidentiality/integrity scenarios could relate to sharing documents or data outside permitted scope.
- Availability scenarios could relate to overload or cloud service disruption during peak periods.
- Impact must consider affected learner counts, data sensitivity, registration deadlines, and recovery capability.
- Evidence may include sharing configurations, access permissions, logs, load test results, service level commitments, and backup test records.

## Key takeaways

- Rating criteria create a common language for assessing likelihood, impact, and risk levels.
- Scales must tie to objectives, scope, context, timeframe, and risk appetite.
- Each level needs concrete descriptions, indicators, and rationale for consistent application.
- When aggregating multiple impact dimensions, define the rule upfront and preserve special escalation criteria.
- Matrices and score multiplication only support prioritization; they do not produce exact absolute measurements.
- Controls are counted only when deployed and backed by appropriate evidence of effectiveness.
- Rating results must include rationale, evidence, assumptions, owner, and next actions.

Rating criteria form the foundation so qualitative analysis results can be compared and support decisions. When objectives, context, obligations, or acceptance levels change, the organization needs to re-review criteria so ratings continue reflecting true information security risk governance priorities.
