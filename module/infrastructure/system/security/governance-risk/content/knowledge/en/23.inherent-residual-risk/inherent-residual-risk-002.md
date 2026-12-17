# Control Effect

## Lesson Objectives

After this lesson, learners will be able to:

- Explain control effect in information security risk analysis.
- Distinguish inherent risk, current risk, and residual risk based on control status.
- Analyze how preventive, detective, responsive, and recovery controls affect likelihood or impact.
- Separately evaluate the design quality, implementation level, and operating effectiveness of a control.
- Use evidence to determine a reasonable risk reduction level and document assumptions and limitations.
- Avoid double-counting control effects or underestimating residual risk.

## 1. What is Control Effect?

In information security risk governance, **control effect is the impact that one or more controls have on the likelihood, impact, or both of a risk scenario**. Controls can make an event harder to occur, help detect and stop an event from spreading, reduce consequences, or restore operations faster.

For example, multi-factor authentication (MFA) reduces the likelihood that an attacker can use a stolen password alone to sign in. Anomalous login monitoring can help detect a compromised account earlier. Tested backups can reduce outage duration and data loss when systems are encrypted. These three controls act on different parts of the same scenario.

Evaluating control effect helps the organization answer:

- Which event is the control designed to prevent, detect, or reduce the consequences of?
- Does the control cover the relevant assets, users, processes, and attack paths?
- Has the control actually been deployed and is it operating in practice?
- What evidence demonstrates that the control operates effectively?
- Does the control change likelihood, impact, or both? What is the basis for the magnitude of change?
- After accounting for controls, what risk remains and who is responsible for monitoring it?

Risk cannot be concluded to be low simply because an organization has many policies, tools, or processes. What matters is whether a specific control is effective against the scenario being assessed and to what extent that effect has been verified.

## 2. Relationship Between Controls and Risk States

To describe the influence of controls, many governance methodologies distinguish three states:

- **Inherent risk:** the risk level before accounting for the effect of controls.
- **Current risk:** the risk level under current operating conditions, after considering existing controls and their actual effectiveness.
- **Residual risk:** the risk level that remains after treatment measures have been deployed and their effectiveness verified.

Some organizations use the term "residual risk" for risk after considering all existing controls, without separating out "current risk." Therefore, internal procedures must clearly define terminology usage and measurement timing. In this lesson, current risk refers to the present state; residual risk refers to the state after treatment actions have been deployed and verified.

```mermaid
flowchart LR
    A[Inherent risk\nBefore controls] --> B[Apply existing controls]
    B --> C[Current risk\nOperating controls]
    C --> D[Execute treatment plan]
    D --> E[Verify effectiveness]
    E --> F[Residual risk\nPost-treatment]
```

For example, an account takeover scenario may have high inherent risk when a system allows single-password login. If MFA has been deployed for all critical accounts and operates properly, likelihood may decrease in the current risk assessment. If the organization adds login alerts, account lockout procedures, and response exercises, once these measures are deployed and verified, residual risk may decrease further.

An incomplete control plan does not reduce current risk. For instance, if an MFA project is approved but not yet deployed, the assessment must reflect the state without MFA. A lower risk level must not be recorded based on a measure that only exists in a plan.

## 3. How Do Controls Affect Likelihood and Impact?

When analyzing a scenario, it is necessary to clearly identify which part of the event chain a control alters. One measure may influence multiple steps, but it should not be automatically assumed that every control reduces both likelihood and impact.

### Controls That Reduce Likelihood

Preventive controls typically reduce the likelihood of an event initiating or the likelihood of an actor completing a required step. Examples:

- MFA reduces the likelihood of unauthorized login using exposed passwords.
- Patch management reduces the likelihood of exploiting known vulnerabilities.
- Least privilege reduces the number of accounts able to access sensitive data.
- Network segmentation reduces the likelihood of malware spreading from one machine to critical systems.
- Change approval and independent review reduce the likelihood of erroneous or unauthorized changes reaching production.

These controls do not necessarily reduce consequences if the event still occurs. For example, MFA can block certain account takeover methods but does not by itself reduce the number of exposed records if an attacker gains access via another path.

### Controls That Reduce Impact

Detective, responsive, and recovery controls can limit the scope, duration, or consequences of an event. Examples:

- Anomalous login alerts help detect compromised accounts early.
- Query rate limiting and bulk download alerts can restrict the amount of data exfiltrated.
- An incident response plan helps isolate infected machines and reduce spread.
- Offline or immutable backups, when protected and tested, help restore data after ransomware.
- Redundant systems help maintain service when a primary component fails.

Some detective controls do not prevent the initial event. They can reduce impact by shortening attacker dwell time or limiting the number of affected assets. Without timely response capability, alerts alone may not produce meaningful impact reduction.

### Controls That Can Affect Both Dimensions

A multi-layered control can both reduce the likelihood of an event progressing and reduce consequences. For example, network segmentation combined with traffic monitoring can reduce the likelihood of malware spreading and help detect affected network zones earlier. However, each specific mechanism must be analyzed to avoid crediting the same effect twice.

| Control type | Common effect | Examples |
|---|---|---|
| Preventive | Reduces the likelihood of an event initiating or succeeding. | MFA, patching, least privilege, physical access control. |
| Detective | Detects events early, helping limit scope and duration of impact. | Log monitoring, anomaly alerts, malware detection. |
| Responsive | Stops an event from continuing or spreading. | Host isolation, account lockout, incident handling procedures. |
| Corrective/recovery | Restores an acceptable state and reduces prolonged loss. | Backup restoration, failover, business continuity plans. |
| Deterrent | Reduces motivation or willingness to perform the action. | Monitoring notices, internal sanctions, logged entry controls. |

The classification above is functional. One control may serve multiple purposes depending on how it is implemented. What must be recorded is its specific effect on the scenario under assessment.

## 4. Good Control Design Is Not Enough

To evaluate control effect, at least three aspects must be examined: design, implementation, and operation.

### Design Effectiveness

Design is effective when the selected control aligns with the root cause or step of the scenario, has a clear objective, has an owner, and is capable of reducing risk as intended.

For example, an organization mandates MFA for administrative accounts to reduce unauthorized access risk. The design must define account types, systems, authentication methods, exception cases, and lost-device handling. If MFA is only enabled for office staff while omitting service accounts and cloud admin accounts, the design does not adequately cover the risk scope.

### Implementation

The control must be configured, resourced, and integrated into actual processes. A policy may be approved without being configured on systems; a tool may be purchased without being connected to the log sources that need monitoring.

For example, an MFA requirement list has been issued, yet configuration reports show several administrative accounts still sign in with a single password. In that case, the control is not fully implemented and cannot be credited as effective across the entire scope.

### Operating Effectiveness

A control is operating effectively when it functions consistently as required, at the right frequency, by the accountable people, and with exceptions handled. It is necessary to consider whether the control is sustained over time or only works at the moment of inspection.

For example, a system has an anomalous login alerting feature, but alerts are not routed to on-call personnel, or alerts are delivered without anyone handling them within SLA. The control exists technically, yet its operating effectiveness is degraded.

These three aspects are sequential. An unsuitable design will not produce the intended effect; a good design not yet implemented does not reduce risk; an implemented control that does not operate properly can lose effectiveness.

## 5. Evaluating Control Effectiveness

Each control can be assessed using the following questions:

1. **Objective:** Which event is the control intended to prevent, detect, or mitigate?
2. **Scope:** Which systems, data, accounts, locations, and vendors does the control cover?
3. **Design:** Does the mechanism fit the root cause and event pathway?
4. **Implementation:** Have configurations, procedures, and resources been put into operation?
5. **Operation:** Does the control operate continuously, at the right frequency, with accountable handlers?
6. **Exceptions:** Are any accounts, devices, applications, or processes out of scope? Are exceptions approved and tracked?
7. **Evidence:** What data, records, or test results can verify effectiveness?
8. **Dependencies:** Does the control depend on another person, system, or vendor?

A reference rating scale:

| Level | Label | Interpretation |
|---:|---|---|
| 0 | None/Not suitable | No control exists or the control is unrelated to the scenario. |
| 1 | Weak | Design or implementation has major flaws; low coverage; operating effectiveness unproven. |
| 2 | Partial | Has some effect but significant exceptions or gaps remain; operating evidence incomplete. |
| 3 | Good | Suitable design, broad deployment, and evidence showing consistent operation; minor limitations remain. |
| 4 | Strong | Full coverage of critical scope, consistent operation, periodic monitoring and testing; exceptions tightly managed. |

This scale is illustrative only. The organization must define scoring criteria, evidence requirements, and the meaning of each level. Control scores should not be used as a universal number to subtract directly from a risk score.

## 6. Evidence Proving Control Effect

Evidence distinguishes controls described on paper from controls that actually work. The type of evidence depends on the control's objective and mode of operation.

| Control | Evidence to examine |
|---|---|
| MFA | Configuration reports, covered account lists, exception lists, authentication logs, and privileged account inspection results. |
| Patch management | Asset reports, version status, patch deployment schedules, approved exceptions, and post-patch scan results. |
| Access reviews | Pre-/post-review permission lists, owner confirmations, access revocation records, and change logs. |
| Monitoring and alerting | Alert rules, log sources, test results, alert intake and handling records, and response times. |
| Backup and recovery | Backup logs, copy protection settings, access permissions, restore test results, and measured recovery time. |
| Incident response | Approved plans, on-call rosters, exercise minutes, incident records, and containment/remediation times. |

Prioritize direct, recent evidence that matches the exact scope. A point-in-time configuration screenshot proves the state at capture, but is insufficient to prove consistent operation throughout the year. Multiple types of evidence should be combined for continuous controls.

When evidence is insufficient, record limitations and confidence levels. Do not assume a control works well simply because no incident has occurred; the absence of incidents may be because the control has not been tested or incidents have gone undetected.

## 7. Estimating Risk Reduction

Organizations may use qualitative, semi-quantitative, or quantitative methods to examine risk reduction achieved by controls. The approach must match the approved assessment methodology.

### Qualitative Approach

The assessment team describes likelihood and impact before and after accounting for controls, along with rationale. Example:

- Before MFA: the likelihood of account takeover via exposed passwords is rated level 4.
- After MFA is fully deployed and verified: likelihood may drop to level 2 or 3 depending on remaining attack vectors.
- Impact if a privileged account is still compromised may remain at level 4 because the data and administrative functions remain high value.

The key point is that the control changes likelihood while impact may stay unchanged. The team must describe which attack paths have been blocked and which paths remain.

### Semi-Quantitative Approach

If the methodology uses likelihood (L) and impact (I) scales, the organization may compute a reference risk score:

\[
R = L \times I
\]

Suppose before controls, `L=4`, `I=4`, yielding an inherent risk score of `16`. After verifying that MFA, monitoring, and access restrictions operate effectively, the team assesses `L=2`, while `I=4` remains unchanged. The reference current risk score is `8`.

These numbers only illustrate how the scale is used. They do not mean controls reduced risk by exactly 50%. Qualitative scores are ordinal scales, not directly measured probabilities or loss values. The organization must state criteria, evidence, and rationale for every score change.

### Quantitative Approach

When reliable data is available, the organization can estimate event frequency, success probability, outage duration, or loss before and after controls. For example, exercise results may show recovery time dropped from 12 hours to 3 hours after improving procedures and backups.

Quantitative estimates must specify time horizon, data sources, assumptions, and uncertainty. A reduction should not be extrapolated from a single test if test conditions differ significantly from production reality.

## 8. Avoiding Double-Counting or Overstating Control Effect

Several errors make current or residual risk appear lower than reality:

- **Counting the same effect multiple times:** MFA, password policies, and login alerts may all relate to account takeover. Identify which step each measure blocks and avoid deducting the same portion of likelihood repeatedly.
- **Mechanically adding control scores:** three controls rated 2 do not mean risk automatically drops by six points. Effect depends on relationships, scope, and actual effectiveness.
- **Counting planned controls:** plans to purchase tools or pending policies do not produce current effectiveness.
- **Ignoring exceptions:** a control covering 95% of accounts still leaves 5% requiring separate assessment, especially if those are privileged accounts.
- **Looking only at design:** having a procedure or tool does not mean it is executed properly and continuously.
- **Using overly outdated evidence:** past configuration state or test results may no longer reflect the present.
- **Assuming controls eliminate risk completely:** threat actors may use alternative paths, operational errors can still occur, and controls can fail.
- **Reducing both likelihood and impact without basis:** a preventive measure generally does not reduce consequences if the event still occurs.

Assess each control against the scenario, map the step the control affects, and justify any reduction with evidence. When multiple controls depend on one another, evaluate the effectiveness of the chain rather than assuming independent effects.

## 9. Integrated Example: Ransomware Controls

An enterprise stores order data on internal servers. The scenario is ransomware infiltrating, spreading to the data server, and rendering backups unusable, disrupting sales operations.

### Inherent Risk

Before accounting for controls, the team examines the likelihood of system compromise and encryption of both data and backups. Suppose the internal scale yields `L=4` and `I=5`. Inherent risk is classified as very high according to the assumed matrix.

### Existing Controls and Effects

| Control | Required evidence | Expected effect |
|---|---|---|
| Periodic patching | Asset reports, patch status, and exceptions. | Reduces likelihood of exploiting known vulnerabilities. |
| Network segmentation | Network diagrams, access rules, and traffic test results. | Reduces likelihood of malware spreading to servers and backup zones. |
| Endpoint protection | Coverage reports, update status, alerts, and inspection results. | Reduces likelihood of malware executing or persisting undetected. |
| Immutable backups | Storage settings, delete/modify permissions, backup logs, and restore tests. | Reduces impact by preserving recoverable copies. |
| Response plan | Exercise minutes, on-call lists, and alert handling records. | Reduces detection, containment, and recovery times. |

Suppose the team verifies that preventive controls cover most servers and network segmentation works properly, yet several legacy servers remain unpatched. Immutable backups are configured and restore tests succeeded. The team may assess likelihood dropping from level 4 to level 2 or 3 depending on criteria and exceptions. Impact may drop from level 5 to level 3 or 4 if recovery time and data loss are demonstrably reduced.

Do not automatically choose the lowest level. The team must check whether backups are truly isolated, credentials are protected, deletion rights are restricted, and the test scenario represents a real incident. If a compromised admin account can still delete backups, impact may be higher than expected.

### Current Risk and Residual Risk

Current risk reflects controls operating at the time of assessment. If the enterprise still plans to replace legacy servers and add exercises, incomplete measures are not credited in the current level.

After legacy servers are patched or replaced, response exercises are completed, and results are verified, the organization can re-assess to determine residual risk. Risk still remains because new malware, human error, compromised accounts, or vendor incidents can still occur. Authorized decision-makers must decide whether to accept, monitor, or require further treatment.

## 10. Recording Control Effect in Risk Records

For decisions to be reviewable, records should show the link between scenario, controls, and risk change.

| Field | Information to record |
|---|---|
| Risk scenario | Plausible event, affected assets, and objectives. |
| Inherent risk | Likelihood, impact, and rationale before controls. |
| Related controls | Name, objective, owner, and scope of each control. |
| Effect type | Likelihood reduction, impact reduction, or supporting both. |
| Design and implementation | How the control is designed, deployment status, and exceptions. |
| Operating effectiveness | Inspection results, frequency, uptime, and exception handling. |
| Evidence | Documents, logs, configuration reports, test or exercise results. |
| Current risk | Assessed level after considering operating controls. |
| Treatment plan | Remaining actions, assignee, and deadline. |
| Residual risk | Assessed level after treatment measures are completed and verified. |
| Decision | Accept, monitor, escalate, or further treat; authorized person. |

Brief recording example:

| Field | Illustrative value |
|---|---|
| Scenario | Admin account compromised and HR data accessed without authorization. |
| Inherent risk | Likelihood 4, impact 4; high level per assumed criteria. |
| Controls | MFA, least privilege, login monitoring, and account lockout procedure. |
| Effect type | MFA reduces unauthorized login likelihood; monitoring and lockout reduce duration of unauthorized access. |
| Evidence | MFA coverage report, permission list, alert logs, and handling records. |
| Current risk | Likelihood 2, impact 4; medium level per assumed criteria. |
| Treatment plan | Review service accounts and run compromise account-lockout exercise. |
| Residual risk | Determined only after completing and verifying actions. |

The record must clearly state who evaluates control effectiveness, who owns the risk, and who has authority to accept residual risk. The team deploying controls may provide evidence, but risk acceptance decisions must belong to the appropriate management level per organizational rules.

## 11. When to Re-Assess Control Effect?

Control effect can change over time. Re-assessment is needed when:

- Systems, data, processes, or vendors change.
- Control scope changes, leaving new accounts or devices uncovered.
- Exceptions, misconfigurations, or disabled controls emerge.
- Test, audit, or exercise results show a control fails to meet requirements.
- Actual incidents show a control was bypassed or failed to detect on time.
- Responsible personnel change or handling procedures are no longer followed.
- New threat methods reduce the effectiveness of current controls.
- Contracts, regulations, or risk acceptance criteria change.

Organizations should set periodic review cycles for critical controls and trigger immediate reviews upon events that alter effectiveness. An old risk reduction level should not continue to be used once its evidence is outdated.

## 12. Applied Exercise

A company provides a customer record storage service. The system has MFA for internal users, role-based access control, log monitoring, and daily backups. Review reports show MFA does not cover some service accounts; anomalous access alerts are sent via email without an after-hours on-call schedule; backups have not been restore-tested in six months.

**Requirements:**

1. Write a risk scenario that could expose customer records or make the service unavailable.
2. Determine inherent risk before accounting for the stated controls.
3. For each control, determine whether it affects likelihood, impact, or both.
4. Separately evaluate design, implementation, and operating effectiveness of MFA, log monitoring, and backups.
5. List evidence to collect to verify each control's effect.
6. Propose a current risk level and explain remaining exceptions.
7. Propose treatment actions; describe conditions to meet before determining residual risk.

**Analysis hints:**

- MFA can reduce account takeover likelihood, but uncovered service accounts still leave a risk path open.
- Monitoring can detect anomalous behavior; without after-hours handlers, impact reduction is limited.
- Daily backups do not prove recovery capability. Integrity, access permissions, isolation, and exercise results must be verified.
- Do not credit planned measures as operating controls or deduct points multiple times for the same effect.
- Residual risk is determined only after treatment actions are completed and effectiveness is verified.

## Key Takeaways

- Control effect is the impact of controls on the likelihood or impact of a risk scenario.
- Preventive controls usually reduce likelihood; detective, responsive, and recovery controls usually limit scope, duration, or consequences.
- Design effectiveness, implementation level, and operating effectiveness must be distinguished.
- Evidence must match scope, be sufficiently recent, and demonstrate that the control actually operates.
- Inherent risk excludes controls; current risk reflects operating controls; residual risk is determined after treatment and verification.
- Do not credit planned controls, mechanically add/subtract scores, or count the same effect multiple times.
- Risk reduction must be backed by rationale, assumptions, an owner, and review by an authorized decision-maker.

Properly assessing control effect helps the organization understand which portion of risk is controlled and which remains. These results support investment decisions, treatment prioritization, residual risk acceptance, and maintaining controls aligned with information security risk governance objectives.
