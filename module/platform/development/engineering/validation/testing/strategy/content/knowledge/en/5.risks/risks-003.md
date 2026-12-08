# Assessing Likelihood and Impact on an Appropriate Scale

A validation testing strategy must focus on what could prevent the product from meeting its goals, harm users, or create unacceptable consequences. To choose an appropriate testing scope, the team must assess two core factors of each risk: **likelihood** and **impact if the risk occurs**. Using clear scales helps team members share a common understanding of "high" or "low", compare risks, and decide what needs to be verified or addressed first.

Within **VALIDATION_TESTING_STRATEGY**, risk assessment serves as input for determining hypotheses to test, journeys to prioritize, testing depth, and evidence to collect. A score alone does not prove the product is safe or ready for release. The value of assessment lies in the reasoning, supporting data, designated owners, and decisions derived from those results.

## 1. Understanding Risk and the Purpose of Assessment

### Risk Is an Uncertainty That Can Affect Objectives

A risk is an uncertain event or condition that, if it occurs, can positively or negatively affect objectives. In product risk assessment and validation testing, teams typically focus first on potential harm: users unable to complete work, corrupted or lost data, system downtime, increased costs, or the organization failing to meet its obligations.

Distinctions to make:

- **Risk:** what may occur in the future, uncertain—for example, an identity verification service may respond slowly, preventing users from completing registration.
- **Issue or incident:** what has already occurred—for example, the verification service is currently returning errors and users cannot register right now.
- **Cause:** a condition that can lead to the event—for example, the vendor's rate limit is lower than expected traffic.
- **Impact:** the consequence if the event occurs—for example, registration completion rate drops and the support team receives more tickets.

An existing issue can still generate follow-on risks. For example, a current data synchronization incident could lead to inaccurate reporting in the next cycle. The team must record the current state and assess the remaining uncertainty.

### Why Assess Both Likelihood and Impact

Looking only at likelihood can cause the team to overlook a rare event with severe consequences. Looking only at impact can make every risk seem high because many events, if they happen, carry notable consequences. Assessing both dimensions helps distinguish:

- Frequent events with minor consequences, which can be addressed through routine improvements.
- Infrequent events with very large consequences, which require preventive measures and rigorous verification.
- Events that are both likely and high-impact, which typically require immediate priority.
- Events with low likelihood and low impact, which can be monitored on an appropriate cadence.

The goal is not to produce a neat scorecard. The goal is to apply a consistent assessment method to decide which risks need reduction, which need deep testing, which need monitoring, and who has authority to accept residual risks.

## 2. Describing Risks Clearly Before Scoring

### Writing Risks by Cause, Event, and Consequence

A good risk statement tells readers what may happen, why it may happen, and which goal it affects. Use the structure:

> Due to [cause or condition], [uncertain event] may occur, leading to [consequence for users, product, or business].

Example:

> Due to the vendor sending payment webhooks multiple times when no acknowledgment is received, the same transaction may be processed repeatedly, leading to inaccurate subscription statuses or recorded amounts.

This statement is more specific than "payment risk" because it points out verifiable conditions, events, and consequences. From this description, the team can identify test scenarios: sending duplicate webhooks, dropping acknowledgment responses, restarting the processor, and checking final state consistency.

Other examples:

- Due to setup documentation not explaining access permissions, administrators may grant overly broad permissions, leading to inappropriate users viewing group data.
- Due to the application not checking results after a timeout, users may resubmit an order creation action, leading to duplicate orders.
- Due to test data not representing users on weak networks, the team may miss synchronization defects and overestimate actual completion rates.

### Identifying Affected Objectives and Scope

Every risk must be tied to a meaningful objective or outcome. Objectives may belong to these groups:

- **Users:** completing tasks, understanding status, accessing features, protecting personal data.
- **Product and engineering:** correctness, availability, performance, resilience, compatibility.
- **Business:** revenue, conversion, customer retention, operational cost, and reputation.
- **Organization:** safety, security, privacy, compliance, and contractual obligations.

Specify the impact scope: one user, one customer group, one region, one device type, one business flow, or the entire system. The same technical bug can carry different impact levels depending on the journey and user group involved.

### Avoiding Grouping Multiple Risks into One Item

"Registration may fail" can encompass multiple events: identity verification failure, undelivered emails, duplicate data, misassigned permissions, or external service outage. These events have different causes, probabilities, consequences, and testing methods.

Separate risks when they require different treatments or decisions. They can be grouped under a shared theme, but each item must be specific enough to assign an owner and track.

## 3. Choosing a Likelihood Scale

### Defining the Assessment Timeframe

Likelihood must be tied to a specific timeframe or number of exposures. "Likely to occur" within a single day can mean something completely different from within a year. For instance, a bug with a small probability per transaction can still appear frequently if the system processes millions of transactions.

Before scoring, agree on:

- Timeframe: within one test run, one release cycle, one month of operation, or one year.
- Unit of exposure: per transaction, per session, per account, per integration call, or per deployment.
- Assumed conditions: traffic volume, configuration, version, user group, and environment.
- Evidence: incident history, analytics data, test results, vendor reports, or expert judgment.

Without specifying timeframe and conditions, likelihood scores across risks may not be comparable.

### Five-Level Qualitative Scale

When probability data is insufficient, a qualitative scale helps the team assess consistently. Example:

| Score | Level | Interpretation guide |
|---|---|---|
| 1 | Rare | Could occur only under exceptional conditions; no significant signs in similar contexts |
| 2 | Unlikely | Could occur but not expected under normal operating conditions |
| 3 | Possible | Reasonable grounds to believe the event could appear under some real conditions |
| 4 | Likely | Indicators already exist or similar events frequently appear under expected conditions |
| 5 | Almost certain | Expected to recur or has occurred frequently under the same conditions |

This is a sample scale. The team should replace generic descriptions with examples suited to the product, history, and usage frequency. "Rare" does not mean impossible; "almost certain" does not mean the event will occur every single time.

### Quantitative Scale When Data Is Available

If sufficiently reliable data exists, the team can use probability ranges within an agreed timeframe. Illustrative example:

| Score | Estimated probability within selected timeframe |
|---|---|
| 1 | Up to 5% |
| 2 | Over 5% to 20% |
| 3 | Over 20% to 50% |
| 4 | Over 50% to 80% |
| 5 | Over 80% |

These thresholds are not universal standards. An organization may need different intervals, especially when events are very rare yet carry severe consequences or when exposure counts are very high. Do not assign percentage probabilities merely to create an illusion of precision if no reliable data or estimation method exists.

### Evidence Sources for Estimating Likelihood

Multiple sources can inform the judgment:

- History of defects, incidents, support tickets, and complaints.
- Failure rates by transaction, device, version, or user group.
- Previous test results, field trials, and load tests.
- Frequency of changes to APIs, configurations, data, or dependent services.
- Complexity of the flow, number of handoffs, and number of components involved.
- Input from operators, domain experts, and service owners.

Distinguish "never seen" from "impossible." If the system lacks logs or has never been tested under corresponding conditions, the absence of incidents is not strong evidence of low likelihood. Record the confidence level of the estimate and data gaps.

## 4. Choosing an Impact Scale

### Identifying Impact Across Multiple Dimensions

Impact is not just system downtime. An event may cause minor technical damage while heavily affecting users or organizational obligations. Depending on the product, consider:

- **Users and experience:** inability to complete tasks, data loss, locked accounts, status confusion, or loss of accessibility.
- **Financial and business:** lost revenue, erroneous transactions, refunds, support costs, customer churn, or revenue disruption.
- **Operations:** downtime, number of teams doing manual workarounds, recovery effort, and work backlog.
- **Security and privacy:** unauthorized access, disclosure, modification, or loss of sensitive data.
- **Legal and compliance:** breach of obligations, notification deadlines, contract terms, or regulatory requirements.
- **Safety:** potential harm to people or the environment in relevant products.
- **Reputation and trust:** loss of trust, negative feedback, or damaged customer relationships.

Not every product needs every dimension. Choose dimensions relevant to goals, users, and actual obligations. For security, safety, or compliance risks, apply appropriate specialist criteria and do not let a low composite score mask severe consequences in a single dimension.

### Five-Level Qualitative Impact Scale

The example below applies to a software-as-a-service product. Organizations must adjust thresholds to their scale, criticality, and risk policy.

| Score | Level | Example consequences |
|---|---|---|
| 1 | Negligible | Minor inconvenience with a clear self-service workaround; no data loss; negligible business impact |
| 2 | Minor | A small group faces temporary difficulty; workaround exists; support handles within normal operations |
| 3 | Moderate | An important feature degrades; many users need assistance; noticeable disruption or handling cost |
| 4 | Severe | Core journey blocked broadly; risk of data loss, financial loss, or major reputational impact |
| 5 | Critical | Severe consequences regarding safety, security, privacy, legal obligations, or essential business operations |

The table above provides general descriptions, not operational thresholds ready to apply verbatim. Add measurable criteria where possible, such as number of affected users, downtime duration, transaction value, data classification, recovery time, or notification obligations.

### Using Highest Impact or Assessing Each Dimension Separately?

Two approaches are commonly used:

1. **Take the highest level across relevant dimensions:** useful when a single overall impact level is needed for prioritization. This prevents a severe consequence in one dimension from being averaged down by other dimensions.
2. **Keep separate scores per dimension:** useful when explaining consequences, assigning responsibility to specialists, or tracking multiple distinct objectives.

For example, a defect may affect only a few users yet expose sensitive personal data. A low number of affected users is not enough to conclude overall impact is low. The team must evaluate the privacy dimension separately and apply corresponding specialist criteria.

## 5. Combining Likelihood and Impact

### Five-by-Five Risk Matrix

After agreeing on scales, the team can combine the two scores to support prioritization. A simple way is to multiply the likelihood score by the impact score:

`Risk score = Likelihood score × Impact score`

For example, a likelihood of 4 and an impact of 5 produces a score of 20. The matrix below illustrates how to read the results:

| Likelihood \ Impact | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| 5 – Almost certain | 5 | 10 | 15 | 20 | 25 |
| 4 – Likely | 4 | 8 | 12 | 16 | 20 |
| 3 – Possible | 3 | 6 | 9 | 12 | 15 |
| 2 – Unlikely | 2 | 4 | 6 | 8 | 10 |
| 1 – Rare | 1 | 2 | 3 | 4 | 5 |

An illustrative grouping:

| Total score | Priority level | Suggested action |
|---|---|---|
| 1–4 | Low | Record and review periodically |
| 5–9 | Medium | Identify appropriate controls and monitor |
| 10–16 | High | Plan risk reduction, assign owner, and verify before decision milestones |
| 17–25 | Very high | Prioritize handling; requires explicit decision from authorized person before proceeding or releasing |

These thresholds are illustrative examples only. The team must calibrate them to risk appetite, industry requirements, impact scale, and handling capacity. Do not treat a sample table as official policy without organizational agreement.

### Multiplication Is an Ordering Aid, Not an Exact Measurement

Levels 1 to 5 are typically ordinal scales: they indicate lower or higher levels, but intervals between levels are not necessarily equal. Therefore, multiplication produces a convenient ranking index, not true damage probability or expected loss value.

Two risks with the same total score may still require different handling. For example, likelihood 5 and impact 2 score 10; likelihood 2 and impact 5 also score 10. The second case carries much more severe consequences despite occurring less often, so it may need preventive measures, deep testing, and a different approver.

When financial loss estimation is needed and reliable data is available, the team can use probability and expected loss models appropriately. Do not mix qualitative scores with monetary values or unverified probabilities in the same calculation.

### Applying Supplementary Prioritization Rules

A matrix should not be the sole decision gate. Override rules can be set to ensure special risks receive proper attention:

- Risks that could harm safety, expose sensitive data, or violate obligations must be escalated to specialists and authorized decision-makers, even if the total score is low.
- Risks on core journeys may need higher priority than equal-scoring risks on less critical features.
- Risks that are hard to detect or hard to recover from may require additional testing and monitoring.
- Risks with weak evidence must explicitly state their uncertainty rather than treating the score as a firm conclusion.

## 6. Assessing Confidence in the Judgment

### Distinguishing Risk Score from Confidence Level

Likelihood and impact scores describe the current assessment. Confidence level describes how much evidence the team has to support that assessment. These two concepts are different.

Examples:

- Likelihood is scored 2 because no incidents have been seen, yet the service has only been tested at low load. Confidence may be low.
- Likelihood is scored 4 based on recurring incident metrics over six months across multiple environments. Confidence may be higher.
- Impact is scored 5 because sensitive data may be involved, though the number of affected users is unclear. Security or privacy specialists are needed for further assessment.

Confidence can be recorded on three levels: high, medium, low, along with rationale and data sources. Do not automatically lower a risk score simply because confidence is low. When evidence is lacking, the appropriate action may be further research or controlled experimentation.

### Handling Uncertainty and Missing Data

When metrics are unavailable, record:

- Assumptions currently used for scoring.
- Available evidence and last updated date.
- Unknowns that could alter the score.
- Individuals or teams able to supply information.
- Fastest way to verify and deadline for results.

If the assessment range is wide, record a range instead of a single number. For example, likelihood might lie between 2 and 4 due to insufficient real-load data. After testing or gathering metrics, the team updates the assessment and records the reason for change.

### Using Historical Data Properly

Historical data is helpful, but its representativeness must be checked. A system that has recently changed architecture, user volume, vendor, or operational processes may no longer resemble its prior phase. Check:

- Whether event types and defect definitions match.
- Whether environments, versions, and usage conditions match.
- Whether exposure counts are large enough.
- Whether changes have made old data unrepresentative.
- Whether the incident was fixed or the root cause remains.

No recorded incidents does not equal no incidents occurring. Lack of observability, lack of reporting, or missing logs can artificially depress historical rates.

## 7. Prioritizing Risks in a Validation Testing Strategy

### Connecting Risks to Questions and Evidence to Collect

After assessment, each critical risk needs to be turned into verifiable questions. Examples:

| Risk | Validation question | Required evidence |
|---|---|---|
| Users misunderstand access permissions | Can administrators select the right permissions for each role? | Action observation, permission errors, how users explain permissions |
| Transactions may be processed twice | Does the system maintain one consistent outcome when requests or webhooks are resent? | Transaction status, record counts, logs, and reconciliation results |
| Data may be lost during network drops | Can users resume or recover work after reconnecting? | Data before and after disconnect, sync rates, conflict errors |
| Dependent service may respond slowly | Does the journey maintain clear status when a service exceeds timeout? | Latency, timeouts, retries, UI state, and alerts |
| New users may fail to complete setup | Can the target user group complete onboarding without assistance? | Completion rate, duration, help requests, and feedback |

Not every risk is verified using the same method. Interviews and observation fit understanding needs, comprehension, and behavior. Functional, integration, security, performance, or recovery testing fit verifying system behavior. Field trials and operational data can provide evidence under real usage conditions.

### Determining Testing Depth by Risk Level

Low risks may be covered by routine testing and appropriate monitoring. High risks typically need more layers of evidence, such as:

- Unit testing for processing logic and error branches.
- Contract testing at service boundaries.
- Integration testing with representative configurations and data.
- End-to-end testing for critical journeys.
- Fault, recovery, load, and security testing matching the risk's nature.
- Regression testing after fixes or dependency changes.
- Post-release monitoring and alerting.

Increasing test counts does not automatically reduce risk. Scenarios must cover the described cause and consequence, use reliable data, and verify the final state. A passing test that does not check the right risk creates a false sense of security.

### Setting Decision Criteria Before Testing

For critical risks, the team needs to agree upfront on:

- What conditions count as the control working properly.
- What results cause the risk to be considered reduced.
- Which defects are release blockers.
- Minimum required evidence.
- Who reviews and who holds authority to accept residual risk.
- When reassessment is needed.

For example, for duplicate payment processing risk, criteria might be that after sending the same request or webhook multiple times, the system records only one business transaction, with a consistent and traceable final state. Criteria must be tailored to actual payment contracts and business rules.

## 8. Treating Risk: Mitigate, Avoid, Transfer, or Accept

Assessment is meaningful only when it leads to decisions. Options generally include:

- **Avoid:** change scope or design to remove the condition causing the risk—for instance, not deploying a flow that lacks necessary permission controls.
- **Reduce likelihood:** add input checks, contract tests, training, validation, or configuration controls.
- **Reduce impact:** limit blast radius, enforce least privilege, backups, recovery mechanisms, or incident response procedures.
- **Transfer or share:** use insurance, contract terms, specialized vendors, or shared responsibilities. Transferring does not fully eliminate the organization's responsibility toward users and data.
- **Accept:** decide to proceed with residual risk when it lies within acceptable limits, has a rationale, and is approved by an authorized person.

For each measure, define the owner, deadline, resources, effectiveness verification method, and potential new risks introduced. For instance, retries can reduce transient failures yet place heavier load on a degraded service. Side effects of controls must also be tested.

### Distinguishing Pre-Control and Post-Control Risk

- **Inherent risk:** risk level before accounting for control measures.
- **Current risk:** risk level considering measures actually deployed and backed by working evidence.
- **Residual risk:** risk remaining after executed or planned accepted treatments.

Do not lower scores merely because a measure has been proposed. Reassess only when evidence demonstrates the measure is deployed and working within the relevant scope. If a control was tested only in staging, note the limitation before drawing conclusions about production.

### Monitoring Triggers and Reassessment Conditions

A risk can shift when the product, users, vendors, or environment changes. Define triggers for reassessment, such as:

- Error rates or latency exceeding thresholds.
- Significant increases in traffic or user numbers.
- Vendor changing APIs, quotas, or policies.
- Discovery of vulnerabilities, incidents, or new user feedback.
- Changes in journeys or data types processed.
- Controls failing test criteria.

Reassessment should take place before major decision milestones and when new evidence emerges, rather than only on a fixed schedule.

## 9. Example: Risk Assessment in a Subscription Payment Journey

Suppose a SaaS product lets users pick a plan, pay via an external provider, and activate the subscription through an internal service. The team uses the five-level likelihood and impact scales illustrated above. The assessment window is one release cycle plus initial operations; scores below only illustrate the reasoning approach.

| Risk | Likelihood | Impact | Score | Rationale and evidence to seek |
|---|---:|---:|---:|---|
| Payment webhook processed repeatedly | 3 | 5 | 15 | Provider may resend on timeout; need to test idempotency and reconciliation |
| Confirmation email arrives late | 4 | 2 | 8 | Email service may delay; need to check queues, status, and resend mechanics |
| Subscription not activated after successful payment | 2 | 5 | 10 | Need to check cross-service updates, recovery, and transaction statuses |
| User picks wrong plan due to unclear pricing description | 3 | 3 | 9 | Need to test comprehension, pricing display, and pre-payment confirmation |

From this table, the team should not rely solely on total scores for mechanical ordering. Duplicate webhook risk scores 15 with critical impact, so contract testing, duplicate webhooks, timeouts, concurrency, and final state checks should be prioritized. Subscription non-activation scores 10 yet also carries impact 5; resynchronization and reconciliation options must be determined. Delayed email scores lower, yet clear UI status is still needed so users do not mistake the transaction as failed.

A verification plan may include:

1. Send the same webhook multiple times and verify only one business outcome occurs.
2. Simulate the provider processing the transaction while the response is lost.
3. Temporarily stop the activation service after successful payment, then recover it.
4. Reconcile status across the provider, subscription service, and UI.
5. Check notifications when emails are delayed.
6. Observe users selecting plans and explaining amounts and billing cycles before confirmation.

After testing, the team updates likelihood based on evidence, evaluates control effectiveness, and records residual risk. If a dependency could not be verified, the gap and the authorized person deciding how to proceed before release must be explicitly documented.

## 10. Recording and Communicating Assessment Results

### Risk Register

A risk register should contain sufficient information to track from discovery to closure or acceptance. A structure like this can be used:

| Field | Content |
|---|---|
| ID and name | Unique identifier and short title |
| Description | Cause, event, and consequence |
| Affected objective | User, product, business, or obligation |
| Scope | Journey, user group, component, and environment |
| Likelihood | Score, level definition, and timeframe |
| Impact | Score across relevant dimensions and rationale |
| Priority score | Matrix result and override rules if applicable |
| Confidence | High, medium, or low; with evidence |
| Current controls | Deployed measures and effectiveness evidence |
| Next actions | Testing, mitigation, investigation, or acceptance |
| Owner | Person responsible for tracking and handling |
| Deadline and status | Target completion milestone, status, and review date |
| Residual risk | Post-control assessment and approver |

Records should be concise yet specific. Avoid writing "needs more testing" without stating scenarios, owners, or completion criteria.

### Communicating to Stakeholders

When reporting, highlight which decisions the risks may affect, available evidence, remaining unknowns, and proposed actions. Do not present only color-coded tables or scores. Decision-makers need to understand:

- What could happen and who is affected.
- Why the team rated likelihood and impact at those levels.
- How effective current measures are.
- What testing or handling is needed next.
- Whether residual risk falls within acceptable limits.
- Who has authority to decide and when to review again.

If there is disagreement over scores, record the differing assumptions and the evidence needed to resolve them. Do not force consensus by averaging judgments that do not share the same basis.

## 11. Common Mistakes

- **Scoring without a timeframe:** the same risk can be rated differently without agreeing on duration and exposure counts.
- **Using "high" without a definition:** individuals interpret severity from personal experience, producing inconsistent results.
- **Lumping multiple events into one risk:** causes and treatments become muddled.
- **Assessing only financial impact:** overlooks experience, privacy, safety, operations, and obligations.
- **Treating missing data as low likelihood:** lack of observability can cause risks to be underestimated.
- **Treating multiplied scores as damage probabilities:** ordinal points only aid sorting, not exact measurement.
- **Letting low scores hide severe consequences:** safety, security, or compliance risks need dedicated review rules.
- **Lowering scores as soon as measures are proposed:** unimplemented or unverified measures do not reduce real risk.
- **Failing to link risks to tests:** assessment tables alone produce neither evidence nor decisions.
- **Failing to update when context changes:** old data may stop being representative after changes to product, load, or dependencies.

## 12. Required Outputs Before Finalizing Risk Assessment

An assessment adequate for a validation testing strategy should contain:

1. **Specific risk list:** each item has cause, event, consequence, affected objectives, and scope.
2. **Likelihood scale:** level definitions, timeframe, exposure unit, and evidence sources.
3. **Impact scale:** relevant dimensions, per-level criteria, and rules for handling severe consequences.
4. **Prioritization matrix and rules:** how scores combine, action thresholds, and override cases.
5. **Confidence assessment:** assumptions, data gaps, and certainty level of judgments.
6. **Treatment plan:** measures, owners, deadlines, and effectiveness verification methods.
7. **Test plan:** validation questions, scenarios, environments, data, and decision criteria.
8. **Residual risk:** post-control level, acceptance rationale, and authorized person.
9. **Reassessment conditions:** triggers, review cadence, and operational signal sources.

Before using the results to make decisions, review:

- Is each risk tied to a specific objective and journey?
- Does the description clearly state cause, event, and consequence?
- Does the likelihood scale have clear timeframes and assessment conditions?
- Does the impact scale cover consequences important to the product?
- Are evidence sources and score confidence recorded?
- Is the matrix used as a prioritization aid rather than an absolute conclusion?
- Do severe risks have dedicated review rules?
- Does every priority risk have corresponding measures, owners, and tests?
- Has residual risk been reviewed and accepted by an authorized person?

Once these elements are agreed upon, the team can allocate testing resources according to risk level, focusing on what can defeat product goals and protect users. Scales need calibration whenever operational data, new incidents, or context changes emerge. Risk assessment is therefore an iterative activity throughout the validation lifecycle, from hypothesis formation to post-release product monitoring.
