# Risk Before and After Controls

## Introduction: Understanding What Controls Reduce and What Remains

An enterprise operates a customer relationship management (CRM) system in the cloud. Administrative accounts can access personal data and service configurations. If an attacker compromises this account, they can read data, alter configurations, or disrupt the service. Before considering protective measures, the organization assesses the scenario as likely to occur with very severe consequences. The technology team then deploys multi-factor authentication, privileged access management, login monitoring, and isolated backups. These measures reduce takeover likelihood, enable early detection, and shorten recovery time. However, they do not eliminate the threat completely: accounts can still be misused, configurations can still go wrong, and data can still be accessed without authorization.

To make sound decisions, the organization must distinguish **inherent risk** and **residual risk**. Inherent risk describes a scenario's exposure before considering the effectiveness of controls. Residual risk describes the risk level that still exists after considering controls that are actually designed and operating. Together, these two perspectives help the organization understand the nature of the scenario, evaluate the contribution of controls, and determine the remaining risk requiring further treatment or acceptance.

In the **SECURITY_GOVERNANCE_RISK** module, comparing risk before and after controls supports asset identification, likelihood and impact assessment, response selection, comparison against risk appetite, and residual risk monitoring. Outcomes must be tied to a risk owner, control owners, evidence, and decision authority.

Post-control scores do not automatically drop just because an organization purchased tools or issued procedures. Only controls relevant to the scenario, deployed across the right scope, and backed by effectiveness evidence justify changing the assessment. A preventive control may reduce likelihood; a recovery control may reduce impact; some controls affect both. Distinguishing these mechanisms is essential for credible residual risk assessment.

## 1. What Are Inherent Risk and Residual Risk?

### 1.1. Inherent Risk

Inherent risk is the risk level of a scenario before accounting for the effectiveness of controls designed to manage that scenario. It helps answer: without considering controls, what level of exposure could the organization face from the assets, activities, threats, and vulnerabilities under review?

An inherent risk assessment requires a concrete scenario description, for example:

> Because administrative accounts have broad access to the CRM system, an attacker could compromise an account and access customer data, leading to information disclosure, incident response costs, legal obligations, and loss of trust.

When assessing inherent risk, the analysis team estimates likelihood and impact according to organizational methodology, assuming credit for existing control effectiveness has not yet been applied. Baseline conditions such as asset criticality, exposure level, operating environment, and actor capability must still be considered. Inherent risk is not an imaginary scenario detached from reality.

### 1.2. Residual Risk

Residual risk is the risk level remaining after considering existing controls and their actual effectiveness. It answers: given the measures currently deployed and operating, what level of risk can the organization still face?

For example, the CRM system applies MFA for administrative accounts, PAM for session-based access, anomalous login alerts, and isolated backups. These controls can:

- Reduce the likelihood of account takeover.
- Limit the duration and scope of privileged access use.
- Increase the ability to detect anomalous behavior.
- Reduce recovery time if data or services are affected.

Risk still remains because controls can be bypassed, configurations can be wrong, valid accounts can be abused, or incidents can arise from another attack path. Residual risk must reflect the remaining exposure after evaluating evidence, not the risk level the organization wishes to have.

### 1.3. Distinguishing from Target Residual Risk

In a risk treatment plan, the organization may set a target risk level to be achieved after deploying planned measures. Distinguish:

- **Current residual risk:** the present remaining risk, after considering controls genuinely operating today.
- **Target residual risk:** the target remaining risk level after completing approved treatment measures.
- **Inherent risk:** the risk level before considering control effectiveness.

A new control still in planning or testing must not be counted as an operating control when assessing current residual risk. It can be used in a target scenario, provided conditions and deadlines are clearly recorded.

### Comparing the Three Concepts

| Concept | Timing/Perspective | Key question |
| --- | --- | --- |
| Inherent risk | Before considering controls | What exposure could the scenario cause if controls are not yet credited? |
| Current residual risk | After considering operating controls | With existing controls, what portion of risk still remains? |
| Target residual risk | Assuming completion of treatment plan | If planned measures work as designed, what is the target risk level? |

## 2. Why Assess Risk Before and After Controls?

**Understand initial exposure.** Inherent risk helps identify which scenarios carry large potential consequences, even if the organization currently has many protective measures in place.

**Evaluate control contribution.** Comparing both perspectives checks whether controls genuinely reduce likelihood or impact as expected.

**Identify gaps.** If residual risk remains high, the organization may need additional controls, architectural changes, scope reduction, or escalation.

**Prioritize investment.** High inherent risk with low, well-evidenced residual risk may warrant a different priority than medium inherent risk with weak controls or missing evidence.

**Compare with risk appetite.** Decision-makers need to know whether residual risk sits within acceptable limits.

**Establish accountability.** Risk owners and control owners can explain which controls are used, who operates them, what evidence proves effectiveness, and what risk still requires monitoring.

**Track changes.** When assets, threats, technology, or control effectiveness change, residual risk must be re-assessed.

Inherent risk should not be used as a score to pressure or blame units. The purpose is to understand exposure and control effectiveness to support decisions, not to prove one group carries more risk than another.

## 3. Relationship Between Scenario, Controls, and Risk

Before- and after-control assessments are meaningful only when both rely on an equivalent scenario and scope. If the scenario, asset, or time period changes, score differences may not reflect control effectiveness.

A risk scenario should describe:

1. Affected assets, data, services, or objectives.
2. Threats or risk sources.
3. Vulnerabilities or conditions creating opportunity for the event.
4. The event that could occur.
5. Consequences if the event occurs.
6. Scope and assessment time horizon.
7. Controls relevant to the scenario.

Example:

> Because a vendor account has remote access not restricted by time or scope, an outsider could compromise or abuse the account to access production servers, leading to customer data access and service disruption.

Relevant controls may include individual named accounts, MFA, session-based access, service owner approval, network segmentation, logging, and monitoring. A control not directly related to the scenario's progression path should not be used to lower the residual risk score.

### Assessment Diagram

\`\`\`mermaid
flowchart TD
    A[Identify assets and scenario] --> B[Assess inherent likelihood and impact]
    B --> C[Inherent risk]
    C --> D[List relevant controls]
    D --> E[Assess design, implementation, and operation]
    E --> F[Determine control effect on likelihood/impact]
    F --> G[Assess current residual risk]
    G --> H{Compare against risk appetite?}
    H -->|Within threshold| I[Monitor and review]
    H -->|Exceeds threshold| J[Select treatment option or escalate]
    J --> K[Deploy additional controls]
    K --> L[Test effectiveness and re-assess]
    L --> G
\`\`\`

## 4. Assessing Inherent Risk

Inherent risk assessment must follow the approved methodology and scales. Organizations may use qualitative, quantitative, or combined assessments.

### 4.1. Establish Pre-Control Context

The assessment team needs to understand:

- Asset value and criticality.
- Data types and sensitivity levels.
- Exposure to the Internet, users, partners, or physical environment.
- Objectives and services dependent on the asset.
- Relevant threats and actor capabilities.
- Vulnerabilities or exploitable conditions.
- Direct, indirect, and cascading consequences.

It is unnecessary to assume the organization lacks every protective measure in reality. Inherent risk is an analytical view before crediting risk-reducing control effects; scenario conditions must remain plausible and appropriate for the environment.

### 4.2. Assess Inherent Likelihood

Likelihood reflects the probability of a scenario occurring within a defined timeframe before crediting control effectiveness. Consider:

- Prevalence and activity of the threat.
- Asset exposure level.
- Ease of exploiting vulnerabilities.
- Frequency of similar events internally or across the industry.
- Attractiveness of the asset to threat actors.
- Baseline conditions increasing the opportunity for occurrence.

If using historical data, consider under-detection or under-reporting. Never treat the absence of past incidents as proof that likelihood is zero.

### 4.3. Assess Inherent Impact

Impact reflects consequences if the scenario occurs before crediting impact-reducing controls. Consider relevant dimensions:

- Financial and direct/indirect losses.
- Operational and service disruption.
- Confidentiality, integrity, and availability.
- Privacy and impact on individuals.
- Legal, regulatory, and contractual implications.
- Reputation and trust.
- Strategic objectives.
- Human safety or environmental impact where applicable.

A preventive control can reduce likelihood without changing consequences if the event still occurs. Therefore, keep inherent impact distinct before accounting for impact-reducing measures.

### 4.4. Record Assumptions and Limitations

Inherent risk records should state:

- Scenario and scope.
- Assessment time period.
- Scales and methodology.
- Data and sources.
- Assumptions regarding threats, vulnerabilities, and consequences.
- Controls excluded from the inherent portion.
- Confidence level and uncertainties.

Documenting assumptions helps others understand why the rating was assigned and prevents comparing two scores produced by different methods.

## 5. Identifying and Classifying Controls

Before calculating residual risk, determine which controls genuinely relate to the scenario. A control is a measure designed to maintain or modify risk. A control may be a policy, procedure, access rule, technical configuration, monitoring capability, or recovery mechanism.

### 5.1. Classification by Function

| Control type | Purpose | Examples |
| --- | --- | --- |
| Preventive | Reduce likelihood of event occurrence or block attack paths | MFA, least privilege, network segmentation, change approval |
| Detective | Recognize events or deviations in a timely manner | SIEM, EDR, log reviews, anomalous access alerts |
| Corrective | Address consequences and restore proper state | Patching, access revocation, data restoration, configuration fixes |
| Mitigating | Limit the scope or severity of harm | Access restrictions, data export limits, network zone isolation |
| Recovery | Restore operations and data after an event | Immutable backups, DR site, recovery drills |

One control can serve multiple functions. For example, EDR both detects anomalous behavior and can isolate hosts. During assessment, identify which specific mechanism reduces likelihood or impact.

### 5.2. Classification by Implementation Type

- **Governance controls:** policies, standards, accountability assignments, risk assessments, and exception management.
- **People controls:** training, independent verification, segregation of duties, and management reviews.
- **Process controls:** approvals, reconciliations, inspections, handovers, and exception workflows.
- **Technical controls:** MFA, encryption, firewalls, EDR, PAM, DLP, and configuration management.
- **Physical controls:** entry access controls, locks, cameras, sensors, and backup power.

### 5.3. Existing vs. Planned Controls

Status must be distinguished:

| Status | Credited in current residual risk? | How to record |
| --- | --- | --- |
| Deployed with operating evidence | Yes, per verified effectiveness level | Record scope, owner, and test results |
| Deployed without effectiveness testing | Credit only conservatively per methodology | Note missing evidence or incomplete cycle |
| In progress | Do not treat as a fully operating control | Record progress, remaining scope gaps, and transition risk |
| Approved but not yet deployed | No | Record as treatment plan |
| Proposed or under consideration | No | Record as option; does not reduce current residual risk |
| No longer operating or ineffective | No | Update status and re-assess |

If a control covers only part of an asset set, the unprotected portion must be reflected. Effectiveness on one system should not be generalized to an entire system group without evidence.

## 6. Evaluating Control Effectiveness

Residual risk assessment depends on understanding whether controls genuinely reduce risk. Three aspects must be separated:

### 6.1. Design Effectiveness

Is the control designed to address the right root cause, event, or consequence of the scenario? Design should specify objective, scope, accountable person, frequency, trigger conditions, and exception handling.

For example, a policy requires quarterly privileged access reviews without assigning an owner, an account inventory source, or handling for unconfirmed permissions. This design is insufficient to ensure the risk is managed.

### 6.2. Implementation and Coverage

Has the control been deployed across the entire scope requiring protection? Check:

- Which systems, accounts, locations, and data are covered?
- Are privileged, service, or vendor accounts omitted?
- Do actual configurations match the design?
- Are operators trained and appropriately authorized?
- Are there exceptions or legacy components that do not support the control?

### 6.3. Operating Effectiveness

Is the control executed properly, completely, and continuously in practice? Evidence may include logs, review samples, test results, tickets, configuration reports, and sign-off records.

For example, having MFA enabled does not mean every administrative login is protected. Authentication types, exception accounts, service accounts, recovery mechanisms, and bypass possibilities must all be checked.

### 6.4. Illustrative Control Effectiveness Scale

| Level | Description | Usage during assessment |
| --- | --- | --- |
| 0 - Ineffective | No control exists or control cannot address the scenario | No risk reduction |
| 1 - Weak | Incomplete design, low coverage, or frequently unexecuted | Credit only very limited effect if evidence exists |
| 2 - Partial | Design and deployment exist but significant gaps remain | Partial reduction across verified scope |
| 3 - Good | Suitable design, broad coverage, evidenced operation | Meaningful reduction may be credited per methodology |
| 4 - Strong | Independently tested, consistent operation, able to detect/remediate deviations | Better-substantiated reduction; dependencies and limits must still be considered |

This is an example internal scale, not a universal standard. Effectiveness levels should not be converted directly into a risk-reduction percentage without a calibrated methodology.

## 7. Assessing Residual Risk

After identifying controls, the team evaluates how they affect likelihood and consequences.

### 7.1. Residual Likelihood

Residual likelihood is the probability that the scenario still occurs after considering controls with preventive or early-detective effects. Examine:

- Do preventive controls block or impede the attack path?
- Is coverage complete?
- Can an actor bypass or evade the control?
- Are there alternative attack paths?
- Are detective controls fast enough to prevent the event from becoming a loss?
- Do controls depend on the same identity, network, or vendor?

Detective controls can reduce the likelihood of an event developing into a loss if they detect and contain it before consequences occur. However, if a control only detects after data has already been stolen, it may not reduce the impact of data disclosure.

### 7.2. Residual Impact

Residual impact is the expected consequence after considering controls capable of limiting scope, duration, or harm magnitude.

Examples:

- Network segmentation can restrict lateral spread.
- Access restrictions can reduce the amount of data that can be viewed or exported.
- Isolated backups can reduce service outage and data loss duration.
- Response procedures and drills can shorten containment and recovery time.
- Encryption can reduce data readability when a device or copy is stolen, depending on key management and access context.

Some controls do not reduce the consequences of an event once it occurs. For example, MFA can reduce account takeover likelihood, yet does not by itself reduce the number of exposed records if an attacker already gained access and exported data. Impact should not be reduced solely because MFA exists.

### 7.3. Aggregating Residual Risk

Residual risk is assessed by combining residual likelihood and residual impact using the organization's approved matrix or model. Avoid simple subtraction such as "inherent score minus control score" unless the methodology clearly defines the basis and calibration.

If the organization uses a 5 × 5 matrix, each axis can be re-assessed after considering controls:

| Component | Before controls | After controls |
| --- | --- | --- |
| Likelihood | 4 - Likely | 2 - Unlikely |
| Impact | 5 - Severe | 4 - Major |
| Product score on illustrative matrix | 20 | 8 |
| Overall level on illustrative scale | Very High | High |

Scores are illustrative only. Reducing impact from 5 to 4 is justified only if controls genuinely limit consequences and evidence supports it. If controls are purely preventive, impact may remain 5 even as likelihood drops.

## 8. Do Not Equate Residual Risk with Risk Appetite

Residual risk is the assessment result of remaining risk. Risk appetite is the amount and type of risk an organization is willing to accept in pursuit of objectives; risk tolerance specifies acceptable variation within a defined scope.

After assessing residual risk, the organization compares it with appetite and thresholds:

- **Within appetite:** operations may continue and be monitored under defined mechanisms.
- **Near threshold:** requires close monitoring, defined alert conditions, and re-assessment timing.
- **Exceeds threshold:** requires treatment, exposure reduction, activity avoidance, or escalation to an authorized level.
- **Not permissible to accept:** may result from mandatory obligations, human safety, or policy limits; requirements must be met rather than seeking acceptance as a routine exception.

Having residual risk within appetite does not mean the organization may stop monitoring. Threats, assets, controls, and environments can change. Acceptance requires an owner, rationale, duration, or review triggers per policy.

### Example Comparing with Appetite

A customer service has a High residual risk, while the organization's acceptance threshold for personal data exposure risk is Medium. The risk owner cannot unilaterally conclude that High is acceptable because the service is running stably. They must submit a plan for additional measures, data restrictions, or operational changes until risk is within threshold, or escalate via exception governance if permitted by authority.

## 9. Practical Example: Assessing Before and After Controls

A company uses a CRM platform to store customer information. Administrative accounts have permissions to export data and modify configurations. The scenario to assess is account compromise and unauthorized data access.

### 9.1. Scenario Description

> Because administrative accounts have broad permissions and can be accessed remotely, an actor could compromise credentials or abuse a valid session to access customer data, leading to data exposure, response costs, and privacy impact.

### 9.2. Inherent Risk Assessment

Suppose the organization uses 5-level likelihood and impact scales:

| Component | Level | Illustrative rationale |
| --- | --- | --- |
| Inherent likelihood | 4 - Likely | Remotely accessible accounts, credentials susceptible to phishing; broad account permissions |
| Inherent impact | 5 - Severe | Sensitive data accessible, impacting many customers |
| Inherent risk | 20 - Very High | Per illustrative 5 × 5 matrix |

### 9.3. List Existing Controls

| Control | Objective | Evidence to review |
| --- | --- | --- |
| MFA for admin accounts | Reduce takeover likelihood via single passwords | Configuration, account lists, authentication method checks |
| PAM and session-based access | Limit permissions and usage duration | Approval logs, access sessions, and permission revocation |
| Periodic access reviews | Remove unneeded permissions | Review reports, owner confirmations, and revocation tickets |
| Login and data export monitoring | Detect anomalous behavior | Alerts, queries, handling outcomes, and response times |
| Network segmentation | Restrict access from CRM to other systems | Network diagrams, firewall rules, and test results |
| Isolated backups | Limit downtime and loss when data is destroyed | Logs, restore test results, and backup admin permissions |

### 9.4. Control Effectiveness Assessment

The team verifies that MFA covers all admin accounts, PAM genuinely restricts sessions, access reviews have completion evidence, and alerts are handled within SLA. If some service accounts do not support MFA or backups share the administrative domain, these gaps must be recorded.

Suppose evidence shows controls are suitably designed and mostly operate well, yet some service accounts have not been migrated and export detection does not cover all paths. The team should not score absolute effectiveness; coverage and exceptions must be reflected.

### 9.5. Residual Risk Assessment

Suppose after considering controls:

| Component | Level | Explanation |
| --- | --- | --- |
| Residual likelihood | 2 - Unlikely | MFA, PAM, and monitoring reduce takeover opportunities and prolonged abuse |
| Residual impact | 4 - Major | Segmentation and permission limits reduce scope, but sensitive data can still be accessed |
| Residual risk | 8 - High | Per illustrative 5 × 5 matrix |

Impact does not drop to low because a privileged account can still be abused and data exported. Backups help restore data and services, but cannot recall already disclosed copies of data. This shows each consequence must be evaluated separately rather than assuming one control addresses every impact dimension.

### 9.6. Decision and Treatment Plan

If organizational appetite requires sensitive data exposure risk not to exceed Medium, High residual risk requires further treatment. Actions may include:

- Eliminating or migrating service accounts that do not support strong authentication.
- Reducing data export permissions and requiring independent approval.
- Adding detection and alerts for anomalous data exports.
- Re-checking segmentation and vendor permissions.
- Testing response procedures for privileged account compromise.
- Defining deadlines, assignees, and completion evidence.

After completion, the organization must test effectiveness and re-assess residual risk. Scores may be updated only when new evidence exists.

## 10. Ways to Quantify Risk Reduction

Organizations may use different methods to estimate control impact. Selection depends on data availability, maturity, and decision type.

### 10.1. Qualitative Assessment

Qualitative assessment uses rating scales and descriptive criteria. The team examines how controls shift likelihood or impact from one level to another, with rationale.

Advantages:

- Easy to apply when quantitative data is limited.
- Can account for non-financial impacts.
- Easy to explain to risk owners and leadership.

Limitations:

- Depends on assessor judgment.
- Hard to compare across units if criteria are unclear.
- Risk of overestimating control effectiveness when evidence is lacking.

To increase consistency, define scales, calibrate across teams, and document rationale for every change.

### 10.2. Quantitative Assessment

When data is available, the organization can estimate control effects on:

- Frequency of loss events.
- Probability that an event leads to loss.
- Average loss magnitude or loss distribution.
- Outage duration and recovery costs.
- Data scope or number of affected individuals.

For example, before controls, a model estimates 0.4 loss events/year, with an average loss of 600 million VND/event. After deploying evidenced controls, estimated frequency drops to 0.15 events/year and average loss to 450 million VND/event. Illustrative annual expected loss:

\[
\text{Inherent AEL} = 0.4 \times 600 = 240 \text{ million VND/year}
\]

\[
\text{Residual AEL} = 0.15 \times 450 = 67.5 \text{ million VND/year}
\]

The estimated reduction is 172.5 million VND/year under model assumptions. This is not guaranteed savings; results depend on data quality, assumptions, scope, and control effectiveness. Check that loss components are not double-counted and verify which parameters each control actually affects.

### 10.3. Do Not Subtract Control Scores Mechanically

Some internal methodologies use control weights or multipliers. If used, definitions, calibration basis, and validation are required. Avoid applying formulas like:

\[
\text{Residual score} = \text{Inherent score} - \text{Control score}
\]

unless the methodology was designed, validated, and approved for that purpose. Likelihood and impact scores are usually ordinal scales; subtraction may have no mathematical meaning. A clearer approach is to re-assess likelihood and impact after considering controls under the same criteria.

## 11. Control Interactions and Aggregated Risk

A scenario typically involves multiple controls. Combined effectiveness does not necessarily equal the sum of individual effects.

### 11.1. Complementary Controls

Controls can reinforce one another:

- MFA makes account takeover harder.
- PAM limits permissions and access duration.
- SIEM detects anomalous behavior.
- Network segmentation limits lateral movement.
- Isolated backups enable recovery after sabotage.

Layered controls create multiple opportunities to stop or reduce consequences. However, verify whether they are sufficiently independent or share a dependency on the same identity, network, or governance platform.

### 11.2. Controls with Shared Dependencies

If MFA, PAM, and monitoring all rely on a single identity service, an identity outage or compromise can weaken multiple controls simultaneously. When assessing residual risk, consider:

- Shared components and single points of failure.
- Administrative permissions over control systems.
- Possibility of controls being disabled together.
- Shared vendors or infrastructure zones.
- Emergency procedures that may bypass controls.

Do not assume controls are independent if they share failure conditions.

### 11.3. Avoiding Double-Counting Effectiveness

For example, MFA and strong authentication may be two names for the same control. Counting two separate likelihood reductions will underestimate residual risk. The organization should maintain a control catalog with identifiers, descriptions, scopes, and dependency relationships.

### 11.4. Compensating Controls

When legacy systems do not support a standard control, the organization may use compensating measures such as network isolation, restricting access via a jump host, enhanced monitoring, and independent checks. Compensating controls must:

- Address the true root cause or progression path of the scenario.
- Have defined scope and an accountable person.
- Have operating evidence.
- Be evaluated for effectiveness and limitations.
- Have an expiration date or review condition if temporary.

## 12. Residual Risk After Treatment and Acceptance Decisions

After deploying controls, residual risk may still exceed appetite. The organization must decide whether to mitigate further, avoid the activity, transfer/share, or accept within authority limits.

### 12.1. Conditions for Accepting Residual Risk

Acceptance records should include:

- Scenario description, assets, and affected objectives.
- Inherent risk and current residual risk.
- Controls considered and effectiveness evidence.
- Remaining gaps or limitations.
- Reason why further treatment is not feasible or why acceptance is chosen.
- Alternative options considered.
- Risk owner and approver with proper authority.
- Scope, duration, conditions, and monitoring measures.
- Triggers for re-assessment or revocation of the decision.

Risk acceptance must not be used to waive legal obligations or mandatory requirements. If the organization lacks authority to accept a consequence or activity, it must modify the activity to meet requirements.

### 12.2. Time-Bound Acceptance

Some risks may be temporarily accepted while the organization implements changes. The decision must include an expiration date, check milestones, compensating controls, and an exit plan. Do not automatically renew upon expiration without re-assessment.

### 12.3. Monitoring Residual Risk

Residual risk must be reviewed when:

- Threats or attack techniques change.
- Assets, data, scale, or exposure change.
- Controls fail, are disabled, or lose coverage.
- New incidents or near misses occur.
- Vendors or technologies change.
- Audit results find controls ineffective.
- Risk appetite or obligations change.
- Exceptions or acceptance decisions near expiration.

## 13. Evidence Required to Prove Controls Reduce Risk

To substantiate residual risk, the organization needs evidence that controls are designed, deployed, and operating properly.

| Control | Usable evidence | What to verify |
| --- | --- | --- |
| MFA | Configurations, account lists, exception reports, check results | Are critical accounts covered and exceptions managed? |
| PAM | Privileged account lists, session approvals, access logs | Are permissions restricted by task and time? |
| Access reviews | Review reports, owner confirmations, revocation tickets | Are reviews on schedule and unneeded permissions revoked? |
| EDR/SIEM | Sensor configs, alerts, response times, investigation records | Coverage scope, detection capability, and post-alert action |
| Network segmentation | Diagrams, firewall rules, connectivity test results | Are unnecessary access paths blocked? |
| Backup/recovery | Backup logs, test reports, drill minutes | Can data be recovered within RTO/RPO? |
| Change management | Change tickets, approvals, tests, rollbacks | Does control operate on critical changes? |
| Incident response | Plans, rosters, drills, incident records | Do roles, times, and decisions meet requirements? |

Evidence must include source, timestamp, scope, executor, and verifier where appropriate. A point-in-time configuration snapshot may not suffice to prove continuous operation. Combinations of configs, logs, sample checks, and drill results may be needed.

## 14. Roles and Responsibilities

| Role | Responsibility in before/after control assessment |
| --- | --- |
| Risk owner | Accountable for scenario, assessment, treatment plan, and residual risk |
| Asset/service owner | Confirms value, scope, dependencies, and impact |
| Control owner | Designs, maintains, and provides evidence of control effectiveness |
| Control operator | Executes controls per procedure and records results |
| GRC/risk management function | Provides methodology, reviews consistency, and aggregates reports |
| CISO/information security | Advises on technical controls, threats, and exposure |
| Unit management | Ensures resources and treats risks within operational scope |
| Approver | Decides on treatment plan or accepts residual risk per authority |
| Internal audit | Independently evaluates design and effectiveness of governance/controls |

Risk owner and control owner may be two different roles. The person accountable for risk needs to understand what controls do and what risk remains; the control operator needs to provide objective evidence. Operators should not unilaterally conclude a risk is accepted if that decision exceeds their authority.

## 15. Before- and After-Control Risk Assessment Process

A practical process may include:

1. **Define scope:** assets, services, processes, objectives, and assessment period.
2. **Describe scenario:** causes, threats, event, and consequences.
3. **Assess inherent likelihood and impact:** using scales and data before controls.
4. **Record inherent risk:** save scores, rationale, assumptions, and confidence level.
5. **List controls:** identify controls directly related to the scenario.
6. **Check status and coverage:** distinguish operating, partial, in-progress, or proposed controls.
7. **Evaluate design and operating effectiveness:** collect evidence, check exceptions and dependencies.
8. **Determine effects on likelihood and impact:** explain the risk-reduction mechanism of each control.
9. **Assess current residual risk:** re-score using the same methodology and scope.
10. **Compare with appetite/thresholds:** determine whether treatment or escalation is required.
11. **Create plan:** assign actions, resources, deadlines, and completion criteria.
12. **Approve and monitor:** record decisions, monitor residual risk, and re-assess upon changes.

### Sample Assessment Table

| Field | Information to record |
| --- | --- |
| Risk ID / Scenario ID | Risk identifier and scenario identifier |
| Asset/scope | System, data, service, and unit |
| Scenario | Cause – event – impact |
| Inherent likelihood | Level, criteria, and rationale |
| Inherent impact | Level by dimension and rationale |
| Inherent risk | Result per methodology |
| Control ID | Control identifier and name |
| Control objective | Control objective |
| Control status | Existing, partial, in progress, or proposed |
| Design effectiveness | Design evaluation result |
| Coverage | Coverage scope and exceptions |
| Operating effectiveness | Operating evidence and check results |
| Control dependency | Dependencies or single points of failure |
| Residual likelihood | Level after considering controls |
| Residual impact | Level after considering consequence-affecting controls |
| Residual risk | Result per methodology |
| Appetite comparison | Within threshold, near threshold, or exceeds threshold |
| Risk owner / control owner | Accountable persons |
| Treatment / decision | Plan, decision, and authority |
| Review trigger/date | Review date or trigger event |
| Evidence references | Records, reports, logs, and verification results |

## 16. Indicators for Monitoring Effectiveness and Residual Risk

Several indicators can help monitor progress:

| Objective | Suggested indicator | Meaning |
| --- | --- | --- |
| Control coverage | Percentage of critical accounts/assets controlled | Detects unprotected scope |
| Operating effectiveness | Percentage of sampled checks meeting criteria | Assesses whether controls are executed properly |
| Exceptions | Count and age of exceptions | Tracks persistent gaps |
| Detection | Mean time to detect and escalate | Assesses ability to recognize events |
| Recovery | Percentage of tests meeting RTO/RPO | Assesses ability to limit consequences |
| Residual risk | Percentage of critical risks exceeding appetite | Identifies exposure requiring decisions |
| Treatment plan | Percentage of risk-reduction actions completed and verified on time | Tracks execution effectiveness |
| Assessment quality | Percentage of assessments with evidence and owner sign-off | Assesses accountability |

Indicators require a definition, source, denominator, owner, frequency, and action threshold. Do not track only the count of deployed controls; check whether controls cover the right assets and operate effectively.

## 17. Common Mistakes

- **Treating inherent risk as risk when the organization has zero protective measures.** Use consistent definitions and assumptions; avoid unrealistic scenarios.
- **Treating residual risk as target risk.** Planned controls are not yet counted in current residual risk.
- **Lowering scores because controls exist on paper.** Design, implementation, coverage, and operating effectiveness must be verified.
- **Reducing both likelihood and impact for the same control without basis.** Specific impact mechanisms must be identified.
- **Subtracting control scores directly from risk scores.** Ordinal scales do not necessarily support meaningful subtraction.
- **Assessing before and after using two different scenarios.** Differences no longer reflect control effectiveness.
- **Ignoring exception assets or accounts.** Overall scores can mask unprotected parts.
- **Summing effectiveness of assumed independent controls.** Multiple controls may depend on one component and fail together.
- **Assessing residual risk without considering appetite.** Leaves unclear whether the remaining level requires treatment or escalation.
- **Accepting risk indefinitely.** Exceptions and acceptance decisions need conditions, an owner, and a review schedule.
- **Failing to update when controls fail.** Residual risk can rise even without an incident occurring.
- **Not storing evidence.** Impossible to substantiate why scores were lowered.
- **Treating one composite score as the entire truth.** Preserve severe impact dimensions and uncertainty levels.

## 18. Self-Check for Inherent and Residual Risk Assessment

When reviewing a risk record, ask:

1. Are the scenario and scope described clearly and consistently before and after controls?
2. Do inherent likelihood and impact have clear rationale and assumptions?
3. Are controls directly related to causes, events, or consequences?
4. Are planned controls mistakenly credited in current residual risk?
5. Have design, coverage, and operating effectiveness been assessed?
6. Is evidence sufficiently recent, complete, and traceable?
7. Has it been determined which controls reduce likelihood and which reduce impact?
8. Have exceptions, dependencies, and common points of failure among controls been considered?
9. Have residual likelihood and impact been re-assessed using the same methodology?
10. Have mechanical control-score subtraction and double-counting of effects been avoided?
11. Has residual risk been compared against appetite and thresholds?
12. Have the risk owner and authorized decision-maker confirmed the decision?
13. Are there a treatment plan, deadline, and re-assessment triggers?
14. Does the record contain enough evidence for an audit to reconstruct the assessment?

If clear answers are lacking, record assessment limitations, identify missing data or evidence, and assign an accountable person to supplement before using results for major decisions.

## Conclusion

Inherent risk describes a scenario's exposure before accounting for control effectiveness; residual risk describes the portion of risk remaining after considering controls currently deployed and operating. Current residual risk must be distinguished from the target residual risk of future plans.

A reliable assessment preserves the same scenario and scope, examines likelihood and impact separately, identifies relevant controls, verifies design, coverage, and operating effectiveness, and explains how controls reduce likelihood or consequences. Scores must not be lowered merely for having documents or tools; every change requires evidence.

After determining residual risk, the organization compares against appetite and thresholds, assigns owners, selects treatment options or accepts per proper authority, and monitors conditions. When assets, threats, controls, or context change, the assessment must be updated so governance decisions always reflect actual risk.
