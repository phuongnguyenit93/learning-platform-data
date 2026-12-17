# Compensating Control

A compensating control is a control measure designed to address a risk or satisfy a control objective when the standard control cannot be fully implemented, is infeasible in the current context, or cannot yet achieve the desired effectiveness. A compensating control must provide an appropriate level of protection for the targeted objective, have a clearly defined scope, have an accountable owner, and have evidence of effectiveness.

In the **SECURITY_GOVERNANCE_RISK** module, compensating controls are part of risk treatment and exception governance. An organization may need this measure when a legacy system does not support a modern security mechanism, a business process faces technical constraints, or deploying the standard control takes time. Decisions to use one must rely on gap analysis, residual risk assessment, approval authority, and a review plan.

A compensating control does not automatically waive legal, contractual, licensing, or framework-specific obligations. If an applicable requirement mandates specific approval conditions, the organization must follow that process. A measure is only considered a suitable compensating control when it is demonstrated to address the right objective, is deployed across the required scope, and is monitored throughout its period of use.

## 1. Why Are Compensating Controls Needed?

In practice, an organization may be unable to deploy a preferred control due to technological limitations, cost, supplier dependencies, transition timelines, or business continuity requirements. Simply noting that the standard control is absent without an alternative safeguard leaves assets and processes exposed to high risk.

For example, a legacy server running a critical business application does not support MFA at the operating system level. The organization cannot upgrade immediately because the application depends on an end-of-life software version. While awaiting replacement, the organization can restrict access through an MFA-protected jump server, permit connections only from a dedicated management network, record session logs, and review privileged access. These measures can partially compensate for the objective of protecting administrative accounts if properly designed and verified.

Compensating controls help organizations:

- Reduce risk while the standard control cannot yet be deployed.
- Maintain an appropriate level of protection for systems or processes with technical limits.
- Manage control gaps in a time-bound and accountable manner.
- Support meeting control objectives via alternative means where permitted.
- Establish a transparent basis for assessing, approving, and tracking exceptions.
- Define conditions required to return to the standard control or replace the system.

Using a compensating control must be treated as a governed decision. If an organization repeats the same measure over a long period without re-evaluation, temporary safeguards can become entrenched weaknesses.

## 2. Distinguishing Compensating Controls from Related Concepts

Terminology may vary across organizations and frameworks. Therefore, definitions must be clearly established in the control management methodology.

| Concept | Meaning | Example |
|---|---|---|
| Primary/standard control | Standard control designed to satisfy a requirement or objective | Direct MFA on the target system |
| Compensating control | Alternative/compensating measure addressing the same objective when the standard control is infeasible or incomplete | Enforcing access through an MFA-protected and monitored jump server |
| Additional control | Supplementary control strengthening protection alongside the standard control | Alerts on logins from unusual locations |
| Temporary control | Short-term measure while awaiting a long-term solution | Restricting network access until upgrade |
| Mitigating control | Measure reducing likelihood or impact of a risk | Network segmentation to limit lateral movement |
| Exception | Governance decision allowing deviation from a requirement within managed scope and duration | Conditional exception approval per authority |
| Risk acceptance | Decision to accept the remaining risk | Accepting low risk within approved thresholds |

A compensating control can simultaneously be a mitigating control or a temporary control, yet the terms are not synonymous. "Temporary" describes usage duration; "compensating" describes role relative to a control objective; "mitigating" describes effect on risk.

An exception is a governance status or decision regarding an unmet requirement. A compensating control is a treatment element that may be included in an exception record. Having a compensating measure does not automatically mean an exception is approved.

## 3. Objectives of Compensating Controls

A compensating control must protect the same objective or an equivalent objective as the standard control. A measure should not be chosen merely because it is easy to deploy or appears security-related.

A control objective typically answers:

- Which asset, information, or activity needs protection?
- Which behavior, event, or condition must be prevented or detected?
- Which scope of users, systems, data, and environments must be covered?
- What level of protection must be achieved?
- What evidence demonstrates the objective has been met?
- What residual risk may still exist?

For example, MFA aims to increase authentication assurance, reducing the chance that one compromised factor suffices to gain access. If a legacy system lacks MFA, merely restricting IP addresses reduces the attack surface but may not fully meet multi-factor assurance objectives. It must be combined with other measures such as strong authentication at an intermediate gateway, device management, privilege restrictions, session logging, and anomaly monitoring.

The critical point is evaluating protection mechanics, not merely comparing the names of two controls.

## 4. When Should Compensating Controls Be Considered?

A compensating control may be considered when the organization has evidence showing the standard control cannot be deployed or cannot meet the objective under current conditions.

Common scenarios:

- Legacy systems do not support required security mechanisms.
- Upgrading or replacing poses a risk of disrupting critical services.
- A supplier does not yet support mandatory features during a transition period.
- A standard control does not fit a specific operational model or architecture.
- A verified technical limitation cannot be immediately resolved.
- The organization needs a transition measure while executing a long-term remediation plan.

Before choosing a compensating control, check whether the standard control can reasonably be deployed via configuration, integration, upgrade, or process adjustments. Do not conclude "infeasible" simply because the deployment team is unfamiliar with the technology, lacks a plan, or lacks allocated budget.

Reasons for not deploying the standard control must be documented with evidence and a re-evaluation deadline. If the cause is merely a budget delay, the organization must assess whether the risk level is acceptable during the wait.

## 5. Conditions for a Measure to Qualify as Suitable Compensation

A measure does not become a compensating control merely by being labeled as one. At minimum, evaluate these conditions:

1. **Clear objective:** specifies the standard control objective supported by the compensating measure.
2. **Addresses the right risk:** provides a mechanism reducing likelihood, impact, or exposure scope of the scenario.
3. **Sufficient scope coverage:** applies to the necessary assets, users, environments, and timeframe.
4. **Effective:** properly designed, fully implemented, and consistently operated.
5. **Evidenced:** independently verifiable via configurations, logs, records, or test results.
6. **Owned:** identifies operator, monitor, and risk owner.
7. **Time-bound and reviewed:** defines an expiration date or event forcing re-evaluation.
8. **Does not introduce greater risk:** assesses new impacts on security, availability, privacy, and operations.
9. **Properly authorized:** complies with internal policies and applicable framework requirements.

If an essential condition is unmet, log the gap and do not report the control as fully satisfying the objective.

## 6. Process for Designing Compensating Controls

Compensating control design should start from requirements and risk scenarios before selecting measures.

A process may include:

1. Identify the unmet requirement or standard control.
2. Describe related assets, systems, processes, and scope.
3. Document why the standard control is infeasible or not yet deployable.
4. Analyze the risk scenario without compensating measures.
5. Define the control objective to maintain.
6. Propose one or more alternative measures.
7. Assess coverage, effectiveness, cost, and operational impact.
8. Identify introduced risks and expected residual risk.
9. Design measurement methods and operational evidence.
10. Submit for approval per authority and external requirements if applicable.
11. Deploy, test, and verify.
12. Monitor periodically and transition back to the standard control when conditions permit.

Do not start by asking "what tool can replace it?" Start with the control objective and the reason the objective is unmet.

## 7. Mapping from Standard Control to Compensating Control

Mapping helps prove that the compensating measure directly addresses the required obligation.

A mapping table should include:

| Field | Content to Record |
|---|---|
| Requirement/control ID | Standard requirement or control identifier |
| Control objective | Objective to protect |
| Standard control | Standard measure and scope |
| Gap | Unmet portion |
| Reason | Rationale for why full deployment is infeasible |
| Risk scenario | Risk scenario created by the gap |
| Compensating control | Proposed compensating measure |
| Coverage | Protected scope and remaining uncovered portions |
| Evidence | Design, implementation, and operational evidence |
| Residual risk | Remaining risk after measures |
| Approval | Approver and approval authority |
| Review/expiry | Review or expiration date |

For example, the requirement is strong authentication for administrative access. The standard control is direct MFA on the system. The gap is an old OS lacking MFA integration. The compensating measure enforces access via an MFA-protected jump server, permits connections only from a management network, restricts privileges, records session video or logs, and reviews access. Mapping must show whether all access paths are forced through the jump server or if direct connection paths remain.

If direct access paths remain, the measure does not cover the full objective. Close those paths, add controls, or explicitly document the unaddressed portion.

## 8. Assessing Equivalence and Protection Level

Equivalence does not mean two controls must use identical technology or identical operations. What must be evaluated is whether the compensating measure delivers an appropriate level of protection for the objective within a specific scope.

Factors to examine:

- Reduction in scenario likelihood.
- Limitation of consequences if an event occurs.
- Detection capability and response time.
- Covered scope of users, systems, and data.
- Resistance to circumvention or disabling.
- Independence from the component holding the weakness.
- Testability and evidence reproducibility.
- Operating conditions and external dependencies.

Do not claim "full equivalence" based solely on a single untested alternative control. Conclusions can be tiered: satisfies objective within verified scope; partially satisfies and requires supplementary controls; or insufficient basis to qualify as compensation.

For certain frameworks or assessment programs, acceptance criteria for compensating controls are explicitly regulated. Organizations must check those rules and avoid assuming internal approval equals external assessor or regulator acceptance.

## 9. Evaluating Design of Compensating Controls

Good design must address the identified cause or consequence. A weak compensating control can create a false sense of security without materially changing the risk level.

Check:

- Is the control objective specifically stated?
- Does the measure link directly to the scenario?
- Are any access points or exception cases omitted?
- Are roles and responsibilities clear?
- Does the control rely on a single account, device, or person?
- Is there a fallback mechanism when the control fails?
- Are measurement criteria and evidence to retain defined?
- Can it operate during incidents or network outages?

For example, using a jump server to compensate for missing MFA on legacy servers is well designed only if all administrative access is forced through the jump server. If administrators can still connect directly from the corporate LAN or use unmonitored local accounts, the objective is inadequately protected.

## 10. Evaluating Implementation and Coverage Scope

After design, verify the control is deployed across the right scope. A control may work well in test environments while failing to cover production, service accounts, or suppliers.

Verify:

- In-scope asset and system lists.
- All accounts, user groups, and access paths.
- Production, testing, and management environments.
- Locations and remote connections.
- Emergency accounts and service accounts.
- Exceptions, legacy devices, and direct access paths.
- Suppliers or third parties with access rights.

Use configuration checks, inventory reconciliations, scope scans, access path testing, and sample reviews. Record counts in scope, counts protected, exception counts, and remediation plans for uncovered items.

If only 95% of accounts are covered, do not report 100% coverage. Uncovered portions require separate actions, owners, and deadlines.

## 11. Evaluating Operating Effectiveness

A compensating control must operate consistently across the evaluation period. Point-in-time configuration evidence does not prove continuous operation.

Example for a jump server:

- Authentication logs show users completed MFA.
- Session logs show administrative actions were recorded.
- Network reports confirm legacy servers have no direct access paths.
- Review records show unneeded accounts were revoked.
- Sample test results confirm alerts were handled per procedure.

Determine inspection frequency commensurate with risk level. Critical controls may require continuous monitoring or frequent checks; stable controls may be reviewed periodically. Frequency must have rationale rather than being chosen for convenience.

If a control failure occurs, evaluate its duration, scope, and potential consequences. Do not merely mark "resolved" without evaluating whether the downtime altered residual risk.

## 12. Combining Multiple Compensating Controls

A single measure may not sufficiently meet an objective. Multiple complementary controls can be layered to build protection.

For example, when a legacy system lacks direct MFA:

- Jump server enforces MFA.
- Management network is segmented.
- Only approved admin devices can connect.
- Admin privileges are restricted by duty.
- Admin sessions are logged and monitored.
- Emergency accounts are protected and reviewed post-use.
- Direct connections are blocked and checked periodically.

Evaluate the independence of layers. If both MFA and monitoring rely on the same identity service, an identity outage can impact both. A separate emergency operating plan may be required, tightly controlled and audited.

More controls do not automatically equate to high protection. Verify whether they genuinely complement one another, cover distinct attack vectors, and operate cohesively together.

## 13. Compensating Controls and Compliance Obligations

A compensating control can reduce risk, yet does not inherently replace a legal, contractual, or standard requirement. Before using one, determine:

- Does the requirement allow alternative measures?
- Are there specific equivalence, approval, or notification conditions?
- Who holds acceptance authority: the organization, customer, assessor, or regulator?
- What evidence must be submitted or retained?
- What are the effective duration and scope?
- What conditions invalidate the alternative?

If a mandatory requirement prohibits exceptions, the organization must meet the requirement, alter operations, or stop the relevant activity. Internal risk acceptance memos cannot legitimize violations of mandatory obligations.

If a framework allows compensating controls subject to external approval, complete that process before claiming compliance under the framework. Internal status should clearly distinguish "implemented," "pending approval," and "approved."

## 14. Link to Risk Exceptions

A risk exception records that a requirement or control is not met under normal conditions. A compensating control can serve as a treatment measure within an exception record.

An exception record may contain:

- Unmet requirement or standard control.
- Rationale and evidence for the limitation.
- Affected assets, systems, and scope.
- Risk scenario and rating.
- Compensating measures and evidence.
- Residual risk.
- Accountable owner and approving authority.
- Duration, conditions, and review date.
- Long-term remediation or replacement plan.

Exceptions should not be approved merely because a compensating measure exists on paper. Evaluate real-world effectiveness and acceptance authority. If measures fail the objective, the organization must add controls, narrow operational scope, or escalate the decision.

## 15. Managing New Risks Introduced by Compensating Controls

Compensating measures can introduce new risks or increase risk in other attributes.

Examples:

- Jump servers become centralized access hubs and attractive targets.
- Session recording of administrative sessions generates sensitive data requiring protection.
- Blocking direct access may cause outages when the jump server fails.
- Emergency accounts may be abused if unmonitored.
- Intermediate control appliances become single points of failure.
- Manual measures increase human error and staff dependency.

Before deployment, assess impacts on confidentiality, integrity, availability, privacy, operations, and resilience. Define controls protecting the compensating measure itself, such as MFA on the jump server, patch management, privilege separation, configuration backups, and independent monitoring.

Post-deployment, update the risk register if new scenarios arise. Do not track only the original risk while ignoring risks created by the treatment itself.

## 16. Determining Residual Risk After Compensating Controls

Post-deployment, evaluate residual risk based on verified controls. Distinguish expected risk in plans from actual risk in operation.

Steps:

1. Confirm scenario and scope.
2. Document unmet standard control and gap.
3. List deployed compensating measures.
4. Test design, scope, and operating effectiveness.
5. Record exceptions, errors, and dependencies.
6. Re-evaluate likelihood and impact.
7. Compare residual risk against appetite and tolerance thresholds.
8. Determine additional actions or acceptance decisions.
9. Record expiration dates and re-evaluation triggers.

Do not lower risk scores merely because a control was purchased or configured. If operational evidence is lacking, reflect that limitation in the assessment.

If residual risk still exceeds thresholds, reduce system scope, add controls, migrate platforms, or halt operations. Risk acceptance must match authority and never substitute for mandatory obligations.

## 17. Approval Process for Compensating Controls

Approval must ensure decision-makers understand the gap, objective, effectiveness, and remaining risk.

Approval submissions should state:

- Related requirement or standard control.
- Rationale why standard control cannot be deployed.
- Analysis of evaluated alternatives.
- Description of the compensating measure and mechanism.
- Coverage scope and exceptions.
- Testing evidence or design evaluation.
- New risks and residual risk.
- Costs, resources, and operational impact.
- Control owner and Risk owner.
- Duration, long-term remediation plan, and termination criteria.
- External approvals if mandated by applicable rules.

Separate proposal, implementation, verification, and approval roles where appropriate. Direct implementers should not be the sole party attesting effectiveness. For critical risks, require independent assessment or peer verification.

## 18. Tracking Expiration and Termination Conditions

Compensating controls are typically used under specific conditions. When conditions change, the measure may no longer be appropriate.

Records must define:

- Effective start date.
- Next review date.
- Expiration date or termination criteria.
- Events forcing re-evaluation.
- Conditions for transitioning to the standard control.
- Accountable tracker.
- Renewal mechanism and approval authority.

Events triggering re-evaluation may include:

- System or application upgrade.
- Supplier adding required security features.
- Changes in architecture or access paths.
- Compensating control failure or exception.
- Emerging vulnerabilities.
- Increased risk level or data scope.
- Changes in legal, contractual, or assessment requirements.
- Reaching the approved expiration date.

Do not auto-renew. Each renewal must verify whether the original rationale holds, whether the measure remains effective, whether residual risk stays within limits, and whether the long-term plan is progressing.

## 19. Transitioning from Compensating Control Back to Standard Control

The long-term goal is usually restoring the standard control or replacing the system with a compliant solution. Transition plans should be managed as a project or risk treatment action.

Steps may include:

1. Define target solution and standard control requirements.
2. Assess dependencies, compatibility, and transition impact.
3. Establish roadmap, budget, accountable owner, and milestones.
4. Test the new solution within a controlled scope.
5. Migrate data, configurations, and access rights.
6. Verify the standard control operates across the entire scope.
7. Confirm no legacy access paths or uncontrolled exceptions remain.
8. Retire or disable unneeded compensating measures.
9. Close the exception after verification and retain evidence.
10. Update the risk register, control register, and asset records.

Do not remove compensating controls the moment a new solution is installed. Verify end-to-end operation and keep a rollback plan during transition.

## 20. Evidence to Retain

Evidence forms the basis for proving a compensating control is properly designed, implemented, operated, and approved.

| Evidence Group | Example | Purpose |
|---|---|---|
| Gap basis | Technical docs, supplier confirmations, inspection results | Prove why the standard control is infeasible |
| Objective mapping | Table linking requirements, standard controls, and compensating measures | Prove the objective is addressed |
| Design | Diagrams, configurations, procedures, privilege definitions | Verify protection mechanism |
| Implementation | Asset lists, accounts, systems, and scope | Prove coverage |
| Operation | Logs, monitoring reports, tickets, review outcomes | Prove ongoing operation |
| Testing | Test scenarios, results, and findings | Verify effectiveness |
| Approval | Exception records, decisions, and conditions | Prove authority |
| Monitoring | Metrics, reports, review schedules, and renewals | Prove continuous oversight |
| Termination | Evidence of migrating to standard control and closing exceptions | Prove controlled retirement |

Evidence must have source, timestamp, scope, creator or verifier, and traceability. An email stating "jump server enabled" does not prove all paths route through it. Reconcile network configs, account lists, logs, and sample tests.

## 21. Metrics for Monitoring Compensating Controls

Metrics can assess quality and sustainability:

| Metric | Meaning | Action on Miss |
|---|---|---|
| Percentage of in-scope assets covered | Assess deployment level | Identify missed items and add controls |
| Operational check pass rate | Assess effectiveness | Investigate failures and re-assess residual risk |
| Exceptions to compensating controls | Spot unprotected cases | Handle exceptions and report per threshold |
| Days to review due | Track deadlines | Schedule assessment and submit renewal if needed |
| On-time remediation rate | Track long-term plans | Escalate schedule delays |
| Time to detect and respond | Measure detection/response capability | Tune monitoring and workflows |
| Related incident count | Track trends | Re-evaluate design and effectiveness |
| Percentage of records with full evidence | Assess verifiability | Supplement records and tighten retention controls |

Each metric needs a definition, formula, data source, owner, frequency, and action threshold. Do not merely count deployed controls; assess whether measures meet objectives and remain suitable.

## 22. Practical Example: Compensating for MFA on a Legacy Server

An enterprise runs an accounting application on a legacy server. The operating system does not support direct MFA for administrative accounts. Immediate upgrading risks disrupting operations because the application depends on legacy versions.

**Gap:** administrative accounts can be used with passwords alone, raising unauthorized access risk if credentials leak.

**Objective:** raise authentication assurance, restrict administrative access paths, and establish activity traceability.

**Compensating measures:**

1. Allow administrative access only via an MFA-protected jump server.
2. Block direct administrative connections from user networks and the Internet.
3. Restrict jump server access to approved administrative devices.
4. Assign individual accounts and apply least privilege.
5. Record session logs and forward them to an independent monitoring system.
6. Periodically review authorized access lists.
7. Separately manage emergency accounts, requiring approval and post-use review.

**Verification:** inspect firewall rules, routing paths, account lists, MFA reports, session logs, and direct connection tests. Check service accounts and supplier maintenance mechanisms as well.

**Residual risk:** risks remain that the jump server could be compromised, emergency accounts abused, or unpatched legacy vulnerabilities exploited. These risks must be assessed and treated separately.

**Long-term plan:** replace or upgrade the system to support direct strong authentication. The compensating control has clear review dates and termination conditions.

## 23. Practical Example: Compensating for Network Segmentation Controls

An industrial legacy device must exchange data with a monitoring system but lacks support for modern network protections. Installing security agents directly may destabilize the device.

**Gap:** the device cannot run standard endpoint agents and uses limited communication protocols.

**Objective:** restrict what the device communicates with, prevent unauthorized access, and detect anomalous traffic.

**Compensating measures:**

- Place the device in a dedicated network zone.
- Allow connections only to required addresses, ports, and protocols.
- Block access from corporate networks and the Internet.
- Use an intermediate gateway to control data flows.
- Monitor traffic and alert on anomalous changes.
- Manage physical access and maintenance procedures.
- Back up configurations and test recovery capability.

**Verification:** review firewall rules, test allowed and blocked flows, reconcile logs, check device inventories, and run incident drills.

This measure does not replace every function of an endpoint agent. Clearly document compensated objectives, missing elements, and remaining risks such as device vulnerabilities or physical access risks.

## 24. Common Mistakes

- Labeling a measure a compensating control without stating the objective being compensated.
- Choosing a control out of convenience without analyzing the risk scenario.
- Assuming having an alternative automatically waives the standard requirement.
- Failing to prove why the standard control is infeasible.
- Neglecting uncovered access paths or omitted assets.
- Evaluating design only without verifying implementation and operation.
- Treating point-in-time logs or config screenshots as sufficient evidence.
- Deploying a compensating control sharing the same failure point as the troubled component.
- Failing to evaluate new risks introduced by the compensating measure.
- Lacking an accountable owner and approval authority.
- Auto-renewing exceptions without re-evaluation.
- Lacking a plan to revert to standard controls or replace the system.
- Reporting lower residual risk than reality when controls cover only part of the scope.
- Closing exceptions immediately upon installing a new solution without verification.

## 25. Compensating Control Self-Review Checklist

| Question | Required Evidence or Action |
|---|---|
| Which standard control is unmet? | Requirement/control ID and gap description |
| Is the reason for non-deployment verified? | Technical docs, supplier confirmations, feasibility analysis |
| Is the maintained control objective clear? | Control objective and risk scenario |
| Does the compensating measure address the right objective? | Mapping and mechanism explanation |
| Is coverage scope complete? | Lists of assets, accounts, environments, and exceptions |
| Is the design suitable? | Diagrams, configs, procedures, and privilege assignments |
| Is the control deployed and operating? | Configs, logs, tickets, and inspection results |
| Are there new risks or shared failure points? | Dependency evaluation and CIA impact |
| Was residual risk re-evaluated? | Risk matrix, assumptions, and evidence |
| Was approval granted by proper authority? | Exception record and decision |
| Do external obligations permit the alternative? | Clauses, guidelines, and needed acceptances |
| Are duration and termination criteria clear? | Review dates, expiry dates, and triggers |
| Does the long-term plan have an owner? | Upgrade/replacement plan and progress |
| Is evidence traceable? | Record repository, source, timestamp, and verifier |

## 26. Learning Outcome Self-Check

Upon completing this lesson, learners should be able to:

1. Explain compensating controls and distinguish them from standard controls, additional controls, mitigating controls, temporary controls, and risk exceptions.
2. Identify appropriate situations to consider compensating measures.
3. Analyze control objectives and risk scenarios before choosing measures.
4. Build mappings among requirements, gaps, standard controls, and compensating controls.
5. Evaluate equivalence, design, implementation, scope, and operating effectiveness.
6. Identify new risks and dependencies created by compensating measures.
7. Assess residual risk and identify approval authorities.
8. Manage exceptions, timelines, renewals, and termination conditions.
9. Collect evidence and metrics to track effectiveness.
10. Plan transitions back to standard controls or system replacements.

Compensating controls help organizations sustain appropriate protection when standard controls cannot yet be deployed, but they only carry value when objectives are clearly defined, coverage is accurate, and effectiveness is proven. Sound governance requires recording rationale, authority, residual risk, expiration dates, and exit plans so compensating measures do not turn into uncontrolled long-term exceptions.
