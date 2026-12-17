# Inherent Risk

When assessing an information security risk, an organization needs to understand the level of exposure before accounting for the effect of controls. Looking only at the controlled state can make a risk appear small because the organization is investing heavily to prevent it. That does not show what the risk level would be if controls did not exist, had not been deployed, or failed to operate.

**Inherent risk** is the level of risk associated with a scenario within a defined operating context, assessed before taking into account the effect of controls. This assessment helps the organization identify its initial exposure, understand why controls are needed, and compare that risk level against the remaining risk after evaluating control effectiveness.

This lesson explains how to understand and assess inherent risk, distinguish it from residual risk, current risk, and target risk, use likelihood and impact, document assumptions, and translate results into accountable risk treatment decisions.

## 1. What is Inherent Risk?

Inherent risk is the risk of a scenario before accounting for the effect of controls designed to prevent, detect, or reduce the consequences of that scenario. During the assessment, the analyst examines assets, objectives, threats, vulnerabilities, exposure, and potential consequences, without using control effectiveness to lower likelihood or impact.

For example, a cloud storage repository containing customer records may be configured for access over the Internet. Before considering controls such as access control, encryption, monitoring, and configuration reviews, the organization needs to understand how an unauthorized access scenario could occur and what consequences it would cause. That forms the basis for assessing inherent risk.

Inherent risk does not mean:

- **The worst imaginable scenario:** the assessment must still be based on a plausible scenario, scope, and defined context, without exaggerating consequences without basis.
- **Risk without context:** asset type, data value, environment, threat actors, vulnerabilities, operations, and organizational objectives must all be considered.
- **A risk certain to occur:** likelihood can still be low even when impact is high; inherent risk is an assessment of likelihood and consequences before controls.
- **The sum of all risks:** each scenario should be identified and assessed separately before being aggregated at the portfolio or organizational level.
- **A permanently fixed score:** when assets, context, threats, or scope change, the inherent assessment may need to be updated.

It is important that the organization clearly defines its methodology: which controls are excluded from the inherent assessment, how baseline system conditions are treated, and how assumptions are recorded. Without shared conventions, different units may score the same scenario on different bases.

## 2. Why Assess Inherent Risk?

Assessing inherent risk makes the scale of a risk visible before controls alter its likelihood or consequences. This helps the organization:

1. **Understand initial exposure:** identify scenarios that could cause significant loss without controls.
2. **Determine control needs:** understand why access control, encryption, monitoring, backups, training, or vendor management are necessary.
3. **Evaluate risk reduction:** compare against residual risk to see how much controls have changed the risk.
4. **Prioritize resources:** focus on scenarios with high inherent risk or severe consequences before factoring in existing control capabilities.
5. **Detect weak or missing controls:** if inherent risk is high and residual risk remains high, the organization may need additional actions.
6. **Justify acceptance decisions:** leadership can see the initial exposure, the effect of controls, and the remaining risk being accepted.
7. **Compare design options:** when selecting a new architecture, vendor, or process, the organization can compare the inherent risk of options before deciding on controls.

If only residual risk is recorded, the organization may overlook that a system relies on multiple layers of controls to keep risk low. When controls weaken or are removed, risk can rise rapidly without an accurate understanding of that dependency.

## 3. Distinguishing Inherent Risk, Residual Risk, Current Risk, and Target Risk

These terms often appear together in risk registers. The organization needs consistent definitions to avoid comparing scores produced under different assumptions.

| Concept | Meaning | Are controls accounted for? |
|---|---|---|
| Inherent risk | The risk level of a scenario before considering the effect of controls | Risk-reducing effects of controls are not credited |
| Residual risk | The remaining risk level after considering controls that are actually deployed and effective | Yes, based on evidence of existing controls |
| Current risk | The risk level at the time of assessment in the current operating state | Typically reflects operating controls; some methodologies use it nearly synonymously with residual risk |
| Target residual risk | The remaining risk level the organization expects to achieve after completing selected treatment actions | Accounts for planned controls, but must be clearly marked as a target state |

In many methodologies, current risk and residual risk are used almost interchangeably. Some organizations distinguish current risk as the present risk level in the actual operating context, and residual risk as what remains after a specific set of controls. Therefore, documentation should state the definition applied rather than assuming all organizations use the terms identically.

Target residual risk is not an achieved result. If a measure is only proposed, approved, or in progress, it must not be credited as an existing control when scoring current residual risk. The target post-treatment level may be estimated, but it must be kept separate from the actual current state.

### 3.1. Relationship Between Risk Levels

```text
Scenario + context + asset + threat + vulnerability
                         ↓
                   Inherent risk
                         ↓
     Consider existing controls and effectiveness
                         ↓
                   Residual risk
                         ↓
             Compare against appetite/limit
                         ↓
            Decide to treat or accept
                         ↓
         Implement actions and re-verify
                         ↓
              Target residual risk
```

Inherent risk and residual risk both refer to a single scenario or a defined scope. If the scope, asset, time horizon, event, or assumptions change between two assessments, a score difference may reflect a change in the object of assessment rather than the effect of controls.

## 4. Relationship with Likelihood and Impact

Inherent risk is typically assessed by examining likelihood and impact before crediting control effects. Residual risk is re-assessed after examining the effectiveness of existing controls.

| Component | When assessing inherent risk | When assessing residual risk |
|---|---|---|
| Scenario | Keep the same event description and scope | Keep the same scenario for comparison; if changed, document the reason |
| Likelihood | Estimate probability of occurrence before risk-reducing control effects | Re-estimate after accounting for preventive controls and controls that limit event escalation |
| Impact | Estimate consequences before mitigating control effects | Re-estimate if controls genuinely limit scope, duration, or consequence severity |
| Evidence | Context, assets, threats, vulnerabilities, exposure, and assumptions | Evidence of control design, implementation, operation, and effectiveness |
| Outcome | Inherent risk level | Remaining risk level in the current state |

Not every control affects both likelihood and impact. Preventive controls typically reduce the likelihood of an event occurring. Detective and responsive controls can limit dwell time, spread, or loss magnitude, thereby potentially reducing the impact of a defined scenario. Recovery controls can reduce outage duration or data loss.

For example, MFA can reduce the likelihood of successful account takeover. Network segmentation can limit the number of systems affected if an account is compromised. Tested backups can reduce the consequences of data loss or prolonged disruption. When scoring residual risk, it is necessary to identify which control affects which component and what evidence supports it.

## 5. Defining the Boundaries of an Inherent Risk Assessment

Before scoring, boundaries must be clarified to avoid accidentally crediting control effects into inherent risk or exaggerating the risk.

### 5.1. Identify Assets and Objectives

Select the asset, service, process, or activity to be assessed. Identify the value and objectives to protect, such as confidentiality, integrity, availability, privacy, compliance, human safety, financial stability, or reputation.

For example, "cloud system" is too broad a scope. "Storage repository containing customer identity records and contact information, accessed by the customer care application" is more specific and helps determine consequences.

### 5.2. Define the Risk Event

Describe an event that can occur, rather than just naming a threat or vulnerability. "Weak password" is a vulnerability; "support account compromised and used to download customer records" is an analyzable event.

### 5.3. Establish Pre-Control Context and Assumptions

Record exposure level, number of users, data types, dependencies, deployment environment, actor capability, and operating conditions. Do not include the effect of controls under evaluation in the inherent score. However, inherent characteristics of the asset and environment must not be ignored: data classification, architecture, Internet connectivity, geographic location, and dependency levels remain part of the scenario context.

### 5.4. Distinguish Baseline Conditions from Controls

Some system characteristics can be difficult to classify. For example, running inside an internal network is an architectural and exposure characteristic; firewalls, network access controls, and monitoring are controls. The organization must clearly define which conditions belong to the baseline context and which are treated as controls so that teams score consistently.

### 5.5. Choose a Time Horizon

Likelihood requires a clear time horizon, such as 12 months or a project lifecycle. Inherent risk and residual risk must use the same time horizon when compared, unless the methodology specifies otherwise and documents the difference.

## 6. Inherent Risk Assessment Process

The following process can be applied to a risk scenario in a risk register.

### Step 1: Define Scope and Objectives

Select the asset, service, process, organizational unit, and assessment time period. Identify objectives or obligations that could be affected. Reference asset inventories, data classifications, BIA, architecture diagrams, and relevant dependencies.

### Step 2: Construct the Risk Scenario

Connect the risk source, condition or vulnerability, event, consequences, and objectives. A template may be used:

> Due to **[risk source]**, in the context of **[asset/scope/condition]**, **[event]** may occur, leading to **[consequences]** and affecting **[objectives]**.

The scenario should be specific enough that assessors understand the same event. If there are multiple events with different consequences or treatments, they should be split into separate scenarios.

### Step 3: Document Pre-Control Context

Record exposure, number of affected assets or subjects, data types, access paths, threats, vulnerabilities, and dependencies. Identify key assumptions and data sources. Do not apply risk-reduction credits from controls in this step.

### Step 4: Estimate Inherent Likelihood

Assess the likelihood of the scenario occurring within the chosen time horizon. Consider incident history, exposure opportunities, threat activity levels, actor capability, vulnerabilities, and environmental conditions. Use the organization's approved likelihood scale and record the rationale.

### Step 5: Estimate Inherent Impact

Assess the consequences if the event occurs before accounting for mitigating control effects. Consider confidentiality, integrity, availability, privacy, legal, financial, operational, reputational, and human safety impacts where applicable. Document scope, duration, and consequence assumptions.

### Step 6: Determine Inherent Risk Level

Combine likelihood and impact using the approved matrix or rules. Do not invent custom multiplication or score conversions outside the organization's methodology. If using ordinal scales, remember that scores are categories for prioritization, not necessarily mathematical quantities with equal intervals.

### Step 7: Record Results and Confidence Level

Save dimension scores, overall level, rationale, assumptions, data gaps, assessor, and assessment date. If information is insufficient, mark the result as preliminary and assign verification tasks.

### Step 8: Identify and Assess Existing Controls

After recording inherent risk, list relevant controls. Identify purpose, owner, scope, design, implementation, and operating evidence. This provides the basis for assessing residual risk in the next step.

### Step 9: Assess Residual Risk and Compare Against Appetite

Re-estimate likelihood and impact after considering controls that are genuinely effective. Determine the remaining risk level and compare it against risk appetite and limits. If residual risk exceeds thresholds, propose treatment, escalate, or request an acceptance decision per proper authority.

## 7. Example Scales and Comparison

An organization may use an approved likelihood-impact matrix to classify risks. The table below only illustrates how inherent and residual levels are expressed, not universal thresholds.

| Level | Likelihood | Impact | General interpretation |
|---:|---|---|---|
| 1 | Very Rare | Negligible | Very low probability and minor consequences |
| 2 | Rare | Minor | Possible but infrequent; localized consequences |
| 3 | Possible | Moderate | Feasible pathway; consequences affect a process or user group |
| 4 | Likely | Major | Multiple favorable conditions; consequences affect critical services or data |
| 5 | Almost Certain | Severe | Event expected to occur; consequences threaten critical objectives |

Do not interpret this table as an automatic formula combining two levels. The organization must use its official risk level matrix to determine low, medium, high, or very high zones. Some matrices may classify two identical score combinations into the same zone; certain special conditions may trigger a mandatory minimum level.

### 7.1. Example: Compromised Support Account

An enterprise runs a customer support system on a cloud platform. Support staff accounts can access customer records. The scenario is defined as:

> Due to external actors conducting phishing campaigns and staff potentially disclosing credentials, a support account could be compromised and used to gain unauthorized access to customer records, causing data exposure and impacting security commitments.

**Inherent risk assessment:**

- Accounts are accessible via the Internet and have permissions to view many customer records.
- Phishing campaigns are a threat with established precedent in the operating environment.
- Without considering MFA, email filtering, login monitoring, and permission restrictions, the takeover pathway is feasible.
- If access succeeds, data belonging to many customers could be viewed or downloaded.
- The assessment team illustrates inherent likelihood at level 4 and inherent impact at level 4. The overall risk level must be looked up in the organization's matrix.

**Control and residual risk assessment:**

| Control | Expected effect | Evidence to verify |
|---|---|---|
| Phishing-resistant MFA | Reduces likelihood that stolen credentials are used successfully | Configuration, account scope, exception reports, test results |
| Email filtering and link protection | Reduces opportunity for malicious emails to reach users | Block reports, missed-email samples, configuration and testing |
| Least privilege | Reduces the number of records an account can access | Permission matrix, access review results, access logs |
| Anomalous login monitoring | Supports early detection and account lockout | Alert rules, on-call schedule, alert handling records |
| Incident response procedure | Limits incident duration and scope | Exercise results, detection/lockout time, incident records |

Assuming controls are broadly deployed, tested satisfactorily, and have no material exceptions, the team may estimate residual likelihood at level 2 or 3 depending on evidence. Impact may remain at level 4 if, upon compromise, remaining permissions still allow viewing many records. If permissions are segmented by customer group and monitoring enables rapid revocation, scenario impact may decrease, provided there is evidence that the consequence scope is genuinely constrained.

The final residual risk score must be based on actual control evaluation. Do not automatically subtract two levels simply because five controls are listed in the table. Each control must be examined for design, coverage, and operating effectiveness.

## 8. Assessing Control Effectiveness Before Determining Residual Risk

The existence of a control in policy or a tool inventory does not prove the control is effective. Before lowering a score from inherent to residual, at least three aspects must be evaluated:

1. **Design:** does the control address the true root cause or pathway of the scenario? Is it aligned with objectives, risk, and scope?
2. **Implementation:** has the control been configured and applied to the relevant assets, users, and processes? Are there exceptions or omitted scope?
3. **Operating effectiveness:** has the control operated consistently throughout the assessment period? Is there evidence of testing, monitoring, reviews, and deviation handling?

For example, a policy requiring MFA for all privileged accounts is evidence of policy design. A configuration report showing MFA enabled on in-scope accounts is implementation evidence. Authentication logs, bypass testing, exception reviews, and remediation records provide further evidence of operating effectiveness.

### 8.1. Evidence That Can Be Used

| Evidence type | Questions to answer |
|---|---|
| Policies and standards | How is the control required? What scope must comply? |
| Configurations and asset inventories | Where and to whom has the control been deployed? |
| Logs and monitoring reports | Is the control operating and detecting events? |
| Test results | Does the control prevent or limit the scenario as designed? |
| Access and exception reviews | Are there excessive permissions, missed accounts, or expired exceptions? |
| Incident and remediation records | When a control fails, how does the organization detect and resolve it? |
| Recovery exercises | Do consequence-mitigating measures actually meet required time and scope targets? |

If evidence is weak or outdated, full control credit should not be granted. The assessment can be marked low confidence, testing can be required, or residual risk can be kept at a conservative level according to the approved methodology.

## 9. How Controls Change Likelihood and Impact

Control analysis must be tied to the scenario. Not every control reduces the same component.

| Control category | Common effect | Examples |
|---|---|---|
| Preventive | Reduces the likelihood of an event initiating or succeeding | MFA, patching, least privilege, email filtering |
| Detective | Reduces time to detect; may limit escalation and consequence scope | EDR, SIEM, anomalous access alerts |
| Responsive | Limits duration, scope, or consequences after an event starts | Host isolation, account lockout, incident coordination procedures |
| Recovery | Reduces outage duration, data loss, or recovery cost | Backups, DR site, recovery testing |
| Transfer/sharing | Allocates part of financial consequences or liability by agreement | Insurance, service contracts, indemnification clauses |

Transfer does not necessarily reduce technical likelihood or impact. Insurance may reduce the financial loss the organization bears itself, but it does not make exposed data secure again or eliminate legal obligations. Vendor contracts also do not guarantee a vendor can recover on time if capabilities and terms are unverified.

For detective controls, it is necessary to clarify at which stage the event is defined. If the scenario is "account compromised," alerts may not prevent the initial compromise but help prevent deeper access. If the scenario is "account compromised and data downloaded," early detection may reduce the likelihood of the scenario completing or reduce the volume of data taken. Scenario boundaries determine how the effect is reflected.

## 10. From Residual Risk to Treatment Decisions

After determining residual risk, the organization compares the result against risk appetite and risk limits. Common treatment options include:

- **Risk avoidance:** stopping or changing the activity that creates unacceptable risk.
- **Risk reduction:** adding or improving controls to reduce likelihood, impact, or both.
- **Sharing/transfer:** allocating part of the risk through contracts, vendors, or insurance while still managing remaining responsibilities.
- **Risk acceptance:** retaining residual risk when the decision aligns with organizational appetite, authority, obligations, and conditions.

If residual risk exceeds appetite, there must be actions, an owner, a deadline, resources, and an escalation mechanism. If temporary acceptance is proposed, the record must document rationale, scope, duration, compensating controls, approver, and review conditions. Acceptance does not make the risk disappear and does not supersede legal or contractual obligations.

Target residual risk is the expected level after actions are completed. Unimplemented controls, expected timelines, dependencies, transition-period risks, and verification methods must be clearly recorded. After implementation, effectiveness must be tested and re-assessed to confirm the actual level.

## 11. Recording Inherent and Residual Risk in the Risk Register

A record can store both levels in the same entry to track treatment progress. Avoid recording only the final score without documenting the inherent baseline and control rationale.

| Field | Information to record |
|---|---|
| Risk ID/Name | Identifier and specific scenario name |
| Asset/Objective | Affected system, data, service, process, and objectives |
| Scenario | Risk source, condition, event, and consequences |
| Time horizon | Likelihood assessment period |
| Inherent likelihood/impact | Scores and rationale before considering controls |
| Inherent risk level | Overall level according to the approved matrix |
| Existing controls | Description, owner, scope, and control type |
| Effectiveness evidence | Test results, logs, configurations, reviews, and exercises |
| Residual likelihood/impact | Scores after considering actual controls |
| Residual risk level | Remaining risk level using the same methodology |
| Appetite/limit | Applicable threshold and comparison status |
| Treatment decision | Avoid, reduce, share/transfer, or accept |
| Target residual risk | Expected level after action completion, if applicable |
| Owner and due date | Accountable person, deadline, and status |
| Assumptions and confidence | Data gaps, information sources, assessor, and update date |

Keep the same scenario ID and scope when updating assessments to maintain traceability. If the scenario changes, create a new version or record per organizational governance rules, and explain why it cannot be directly compared with the old score.

## 12. Common Mistakes

- **Equating inherent risk with the worst imaginable risk:** assessments must be based on plausible scenarios and substantiated context.
- **Factoring controls into inherent risk:** lowers the inherent level before recording the baseline, hiding pre-control exposure from the organization.
- **Using different scenarios for comparison:** changing scope, assets, or consequences between two assessments means the difference no longer reflects control effectiveness.
- **Treating paper controls as effective controls:** policies or tools alone do not prove implementation and operation.
- **Automatically subtracting points by control count:** more controls do not mean a proportional reduction in risk; design, scope, and effectiveness must be assessed.
- **Assuming every control reduces likelihood:** backups or response procedures primarily reduce impact; controls must be mapped to the scenario.
- **Ignoring baseline conditions:** failing to consider exposure, data types, architecture, and dependencies makes inherent assessments unrealistic.
- **Evaluating target state as current state:** incomplete controls must not be credited in current residual risk.
- **Failing to define appetite and authority:** having a residual score without knowing whether it exceeds thresholds or who decides makes the record non-actionable.
- **Not updating when context changes:** changes in systems, threats, vendors, or objectives can alter both inherent and residual risk.
- **Not saving evidence and assumptions:** unsubstantiated scores are difficult to review, explain, or audit.

## 13. Self-Check Exercise

An enterprise uses a cloud platform to store customer records. The storage repository is accessible from the Internet. The organization has deployed data encryption, MFA for employees, quarterly access reviews, and anomalous download monitoring. However, the latest report shows that some service accounts are not covered by MFA and there is insufficient testing evidence for data download alerts.

Assess the scenario:

> An account with access to the storage repository is compromised and used to download customer records without authorization.

Answer:

1. Describe inherent risk before accounting for the stated controls.
2. Identify which controls can reduce likelihood and which can reduce impact.
3. Distinguish design, implementation, and operating evidence for each control.
4. State what information is missing before scoring residual risk.
5. Propose how to record residual risk and actions if this level exceeds appetite.

**Suggested answers:**

- Inherent risk must consider the likelihood of an Internet-accessible account being compromised in a context with customer data and the stated repository exposure. Consequences may include unauthorized data access or download, investigation obligations, and trust impact. When scoring inherent risk, do not lower scores for MFA, encryption, access reviews, or monitoring.
- MFA and access reviews can reduce the likelihood of successful takeover or reduce access scope. Encryption can reduce data readability if keys are independently protected and the attacker cannot access plaintext data. Download monitoring can aid detection and limit scope if alerts work and response is timely.
- MFA policy is design evidence; account lists and configurations are implementation evidence; authentication logs and bypass tests are operating evidence. Similarly, review encryption configuration, key access permissions, and recovery testing; for monitoring, review rules, coverage, on-call schedules, sample alerts, and handling records.
- Verify the number of service accounts, actual permissions, how data is encrypted, key storage and access controls, bulk download capabilities, log completeness, alert thresholds, and response times.
- Only after verifying controls should residual likelihood and impact be estimated. If residual risk exceeds appetite, create a remediation plan, restrict permissions, expand MFA, test alerts, and assign an owner and deadline; any exceptions must be approved per proper authority.

Specific scores depend on the organization's scales and matrix, actual data, and scenario definition. Low residual risk cannot be inferred merely because four controls are listed.

## 14. Connecting Inherent Risk to the Risk Governance Cycle

Inherent risk helps the organization understand pre-control exposure. Residual risk shows the remaining risk after accounting for control effectiveness. Both results are compared against appetite and limits to determine whether treatment, escalation, or acceptance is required. When new measures are deployed, the organization tests effectiveness and re-assesses.

```text
Identify assets and objectives
              ↓
      Construct scenario
              ↓
     Assess inherent risk
              ↓
 Identify and verify controls
              ↓
     Assess residual risk
              ↓
    Compare with risk appetite
              ↓
 Treat / Share / Avoid / Accept
              ↓
 Test effectiveness and re-assess
```

Inherent risk assessment is valuable when the organization maintains a clear boundary between risk context and control effects, uses the same scenario when comparing, and stores evidence for each conclusion. This approach helps leadership understand initial exposure, control effectiveness, and the remaining risk that must be governed.
