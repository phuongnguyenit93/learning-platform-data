# Evaluating Compensating Controls and Their Limitations

A service may not yet satisfy a standard security or operational control by design. For example, a legacy application might not support MFA, a system might be unable to enable field-level encryption, a third-party dependency might not provide sufficiently detailed audit logs, or a redundancy component might not be deployable in the short term. In such cases, an organization may apply **compensating controls** to reduce incident likelihood or limit impact while addressing the root cause.

A compensating control is meaningful only when it addresses the specific risk created by the missing control. An additional firewall, a new dashboard, or a manual approval process does not automatically equal the original control. It is necessary to identify the protected assets and business flows, threat scenarios, control objectives, coverage, bypass resistance, operational reliability, dependencies, and test evidence. Only then can residual risk be evaluated and a decision made on the scope within which it is acceptable.

**Compensating-control assessment** is the process of determining whether one or more alternative controls reduce risk to a level accepted by the organization, under defined conditions and timeframes. This assessment must examine both design and operating effectiveness. A measure that looks reasonable on a diagram but has no owner, is unmonitored, or cannot detect its own failure does not provide reliable protection.

In an Operational Readiness Review (ORR), teams must demonstrate either that mandatory controls are met or that alternative controls are evaluated, tested, approved by proper authority, and time-bound. Records must state residual risk, operating conditions, stop triggers, remediation plans, and monitoring evidence. Simply having an exception ticket or a risk-acceptance signature does not prove a compensating control is effective.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, compensating-control assessment connects risk governance to deployment and handoff decisions. The goal is to clearly understand which controls protect the service, how they can fail, where their limitations lie, and who holds authority over the remaining risk.

## 1. Distinguishing Risks, Controls, and Compensating Controls

Concepts must be kept distinct to avoid misassessment:

| Concept | Meaning | Example |
|---|---|---|
| Risk | Possibility of an event impacting objectives | Administrative account takeover |
| Threat | Actor or condition capable of causing harm | Phishing, malware, insider misuse |
| Vulnerability | Weakness that can be exploited | Application does not support MFA |
| Control objective | Required protective outcome | Only verified individuals can access administrative functions |
| Primary control | Control designed to achieve the objective | Phishing-resistant MFA at sign-in |
| Compensating control | Alternative or additional control reducing the same risk | PAM, JIT access, bastion, and session recording |
| Residual risk | Risk remaining after applying controls | An attacker could still abuse an already-granted admin session |
| Risk acceptance | Authorized decision accepting residual risk | Permitting operation for 30 days subject to monitoring |
| Control exception | Documented deviation from a control requirement | MFA not yet deployed on a legacy endpoint |
| Remediation | Work fixing the root cause or restoring the standard control | Upgrading the application to support MFA |

A compensating control does not eliminate the vulnerability. It alters exploitability, detectability, or impact severity. If a system lacks MFA support, placing it behind a bastion may reduce direct access exposure, but it does not turn the application into an MFA-enabled system.

Do not use the term "mitigated" if only a ticket has been filed or a runbook written. Distinguish planned, implemented, tested, operating, monitored, and accepted states.

## 2. Identifying the Specific Risk Before Selecting Controls

Do not start by listing available tools and looking for reasons to use them. Start with a risk scenario that can be understood and tested.

A risk scenario should include:
- Affected assets, data, or business processes.
- Threat actor or incident source.
- Vulnerability or enabling condition.
- Unwanted event.
- Impact on confidentiality, integrity, availability, safety, or obligations.
- Scope and dependencies.
- Existing controls.
- Risk level before and after controls.

Example:

~~~text
Asset: Production administration interface
Threat: Attacker obtains a privileged user's password
Weakness: Legacy interface does not support MFA
Event: Attacker signs in and changes production configuration
Impact: Service outage, data exposure or unauthorized change
Existing controls: Corporate identity, network firewall and audit logs
Risk question: Can alternative controls reduce unauthorized access and
limit the impact while MFA support is being implemented?
~~~

The scenario must be specific enough to evaluate controls. "High security risk" does not reveal which controls can reduce the risk or what evidence is needed.

## 3. Defining Scope and Trust Boundaries

A control protects only the scope it genuinely covers. Map out:
- Services, components, and environments.
- APIs, UIs, administrative endpoints, and management planes.
- Users, workload identities, and service accounts.
- Network zones, regions, and external connections.
- Data stores, backups, and replication paths.
- Vendors, managed services, and shared responsibilities.
- Operational workflows and break-glass paths.
- Access paths that bypass control points.

For example, a bastion may protect SSH access to servers but not an internet-facing admin API. A VPN may restrict network access without proving the user is operating a secure device. PAM may manage credentials without automatically preventing a valid session from performing harmful actions.

Assessments must list primary paths, secondary paths, automation, support access, and emergency paths. A control can be highly effective on the primary path yet be rendered ineffective by a legacy endpoint or an unmanaged service account.

## 4. Identifying the Control Objective to Maintain

Compensating controls must be evaluated against the control objective, not merely the technology's name or form.

Example objectives:
- Verify user identity before granting access.
- Restrict permissions by role and duration.
- Block direct access from untrusted networks.
- Detect anomalous administrative behavior.
- Protect data from unauthorized reading or modification.
- Preserve recoverability when a zone fails.
- Ensure critical actions have independent approval.
- Detect and handle deviations within defined timeframes.

A primary control may achieve multiple objectives simultaneously. A compensating control often replaces only part of them. Break control objectives into verifiable outcomes, then evaluate each outcome separately.

## 5. When to Consider Compensating Controls

Common situations:
- Legacy technology does not yet support a standard control.
- Architectural changes require time or maintenance windows.
- Dependencies or vendors do not yet provide the needed capability.
- A control is temporarily disrupted while the service must remain available.
- Constraints exist around compatibility, devices, or business processes.
- New risks emerge before remediation finishes.
- Recovery environments have not reached the same hardening level as primary.
- A standard measure cannot be applied to a specific asset group.

Do not use compensating controls to indefinitely prolong technical debt merely for operational convenience. Every temporary measure requires a rationale, timeframe, owner, and exit condition.

If the standard control is a legal, contractual, or mandatory requirement, verify whether alternative mechanisms are permitted. Do not assume another control is "equivalent" and therefore exempts the obligation.

## 6. Distinguishing Substitute and Additional Controls

**Substitute controls** are used to achieve an objective the primary control cannot yet fulfill. They must be assessed for equivalence, scope, and limitations.

**Additional controls** add protective layers onto an existing primary control. They may reduce risk without necessarily replacing a missing control.

Examples:
- MFA and phishing-resistant authentication can serve as additional verification controls at login.
- Bastions and IP allowlists restrict access paths but do not fully replace multi-factor identity verification.
- Session recording supports investigation and accountability but does not itself prevent credential theft.
- Dual approval can reduce unilateral change risk without protecting all data-read operations.

In documentation, specify whether a measure is a substitute or additional control. Do not add up control counts to infer protection strength. Three controls relying on the same identity provider can fail together in a single incident.

## 7. Equivalence Assessment Criteria

A compensating control may be considered suitable when it satisfies these assessment dimensions:

| Assessment Dimension | Question |
|---|---|
| Objective coverage | Which exact control objective does it address? |
| Scope coverage | How many users, endpoints, workloads, and data paths does it cover? |
| Preventive strength | To what extent does it prevent the event from occurring? |
| Detection capability | If bypassed, is it detected in time? |
| Response capability | Can containment or recovery occur within the needed timeframe? |
| Independence | Does it share dependencies or failure modes with the missing control? |
| Bypass resistance | Are there paths that circumvent it? |
| Operational reliability | Does it run continuously and have an owner? |
| Evidence quality | Are there reliable test results and telemetry? |
| Timeliness | Is it effective before the risk arises and maintained for the required term? |
| Reversibility | Can it be disabled, revoked, or safely recovered? |
| Residual risk | Does remaining risk sit within risk appetite and authority? |

Do not rely on a single composite score if it hides a critical dimension. For example, a control with strong detection but no timely containment mechanism may still be unsuitable for severe availability risks.

## 8. Evaluating Coverage and Gaps

Coverage must be measured against real objects and flows:
- Percentage of privileged accounts behind PAM.
- Percentage of endpoints accessible only via bastion.
- Percentage of secrets managed in a vault.
- Percentage of critical actions requiring dual approval.
- Percentage of critical logs collected and alerted on.
- Percentage of workloads with policies enforced.
- Percentage of environments with uniform controls.
- Percentage of vendor access under control.

For instance, PAM protects 98% of admin accounts, but the remaining 2% are high-privilege break-glass accounts without expiry or alerting. One cannot conclude coverage is good solely from 98%; the remaining subset may account for most of the residual risk.

Record both the count and criticality of exceptions. Count-based coverage does not reflect risk-weighted coverage. One account capable of deleting backups can matter more than hundreds of read-only accounts.

## 9. Analyzing Threat Paths and Bypass Potential

Examine how threat actors can circumvent a compensating control:
- Accessing an alternate endpoint outside the bastion.
- Using service accounts or API tokens outside PAM.
- Exploiting local accounts or default credentials.
- Using stale sessions or unexpired tokens.
- Abusing an approver's privileges.
- Modifying allowlists or policies via another management plane.
- Using vendor support access.
- Restoring from snapshots containing old configurations.
- Disabling agents or log forwarding.
- Exploiting unmonitored break-glass paths.

Threat paths should be traced from entry points to assets and impactful actions. A control has value only if it blocks, detects, or constrains actual paths.

~~~mermaid
flowchart TD
    A[Stolen privileged password] --> B{Access route}
    B --> C[Legacy admin endpoint]
    B --> D[API or service account]
    B --> E[Vendor support path]
    C --> F[Network restriction]
    F --> G[Privileged access gateway]
    G --> H[Time-bound session]
    H --> I[Production change]
    D --> J[Identity and token controls]
    E --> K[Vendor approval and monitoring]
    J --> I
    K --> I
    I --> L[Audit and anomaly detection]
    L --> M[Containment and review]
~~~

Diagrams must be adapted to the real architecture. The goal is to spot branches that bypass compensating controls and points sharing common dependencies.

## 10. Classifying Preventive, Detective, and Corrective Controls

Compensating controls can act at different stages:

| Type | Objective | Example |
|---|---|---|
| Preventive | Prevent or reduce likelihood of occurrence | Network allowlist, JIT access, approval gate |
| Detective | Detect abnormal behavior or state | Session recording review, alerts, integrity monitoring |
| Corrective | Limit impact and recover | Revoke session, isolate host, restore known-good state |
| Deterrent | Reduce intent to violate | Notice, accountability, enforced audit |
| Compensating | Reduce risk of an unmet control objective | PAM combined with bastion, dual approval, and alerting |

A control set typically requires multiple types. Detective controls do not replace preventive controls if detection takes longer than damage infliction. Corrective controls are likewise insufficient if data has already been exfiltrated or transactions are irreversible.

## 11. Using Defense in Depth Intentionally

Defense in depth means multiple layers of protection with distinct roles. Multiple layers add value only when they mitigate different failure modes.

Example of protecting admin access:
1. Grant permissions only to approved groups.
2. Require managed administrative workstations.
3. Restrict network routes.
4. Issue time-bound JIT access.
5. Record sessions and command audits.
6. Alert on anomalous actions.
7. Maintain revocation and containment procedures.

Evaluate whether layers are independent or rely on the same component. If all layers depend on the same identity provider, control plane, and admin account, a single compromise could disable multiple layers simultaneously.

## 12. Assessing Compensating Controls for Privileged Access

When a legacy application or device lacks MFA support, a combination may be considered:
- Block direct access from the internet and regular user subnets.
- Permit access only via bastion or privileged access gateway.
- Use individual named identities; disallow shared accounts.
- Grant just-in-time (JIT) access per ticket for short durations.
- Require independent approval for sensitive sessions or actions.
- Manage credentials via vaulting and rotation.
- Restrict source devices to managed workstations.
- Record sessions, commands, and configuration changes.
- Alert on logins outside expected windows, sources, or behavior.
- Revoke privileges and sessions immediately upon completion.

Limitations to document:
- Network allowlists do not prove the user is the right person.
- Bastions themselves can be compromised or misused.
- Session recording does not prevent harmful actions before detection.
- JIT approvals can become rubber-stamped or subject to collusion.
- Credential vaults do not protect an already-stolen active session.
- An overlooked service or local account can bypass the gateway.

## 13. Assessing Compensating Controls for Data Encryption

If a datastore does not yet support required encryption at rest, consider:
- Volume- or storage-layer encryption.
- Restricting access to storage and snapshots.
- Using network segmentation and private endpoints.
- Encrypting at the application layer before writing.
- Managing keys separately from data.
- Monitoring access and exports.
- Limiting copies and backups.
- Controlling console and provider support access.

Limitations:
- Volume encryption may not protect data while the datastore is mounted and a service is authorized.
- Application encryption can break query or search capabilities if improperly designed.
- Keys residing within the same trust boundary as data can be compromised together.
- Encryption does not stop authorized users from reading data.
- Snapshots, exports, and logs may contain data in different forms.
- Key loss can eliminate recoverability.

Data flows must be assessed end to end from source to backups, replicas, logs, caches, and exports—not just a single primary volume.

## 14. Assessing Compensating Controls for Logging and Monitoring

If a component does not emit sufficient audit logs:
- Collect logs from API gateways, proxies, or control planes.
- Use database audit logs or cloud activity logs.
- Record changes through deployment/change pipelines.
- Reconcile state snapshots periodically.
- Increase alerting for privileged actions.
- Restrict direct access and force changes through audited workflows.
- Store evidence outside the protected system.

Limitations:
- Proxy logs may miss internal actions.
- Snapshot diffs show state changes without always identifying who or why.
- Alerts depend on rules and telemetry quality.
- Logs may be incomplete, delayed, or tampered with if inside the same trust boundary.
- Certain data-read actions leave no state diff and are hard to detect via diffs.

If auditability is mandatory, evaluate whether alternative log sources offer sufficient granularity, integrity, and retention.

## 15. Assessing Compensating Controls for Backup and Recovery

If backups are not yet immutable or cannot yet move to isolated storage:
- Separate backup credentials from production admins.
- Restrict delete and retention-change permissions.
- Enable versioning/object lock where feasible.
- Replicate to another account/region.
- Monitor policy changes and delete operations.
- Maintain offline or isolated copies as required.
- Conduct periodic restore testing.
- Maintain independent keys and catalogs.
- Alert when backups are deleted, retention is shortened, or replication stops.

Limitations:
- A cross-region copy can still be deleted if sharing the same identity/control plane.
- Versioning does not prevent every type of deletion or compromise.
- Monitoring detects only after the action.
- Backups may contain corrupted data or malware.
- Restore tests may not represent production data volumes or ransomware scenarios.
- Manual procedures fail easily when teams are impacted simultaneously.

If the risk involves ransomware capable of seizing cloud admin privileges, backups within the same tenant and admin boundary may lack sufficient independence.

## 16. Assessing Compensating Controls for Availability and Resilience

If multi-region or full redundancy is not yet available:
- Reduce blast radius via isolation.
- Maintain spare capacity or warm standby.
- Maintain rehearsed manual failover runbooks.
- Throttle traffic and support degraded modes.
- Monitor dependency health.
- Maintain contacts and vendor escalation paths.
- Maintain verified backup/restore paths.
- Heighten monitoring for early detection.
- Maintain approved business workarounds.

Limitations:
- Manual failover may exceed RTO.
- Spare capacity may be insufficient when multiple services fail together.
- A standby region may still depend on primary identity, DNS, or KMS.
- Degraded modes may not satisfy all business obligations.
- Manual workarounds can introduce data errors or backlogs.
- Monitoring does not prevent a sudden outage.

Do not call an unrehearsed runbook redundancy. Measure actual recovery times and inspect dependencies.

## 17. Assessing Compensating Controls for Vulnerabilities and Patching

When a vulnerability cannot be patched immediately:
- Identify exact versions, components, and exposure.
- Block unnecessary access paths.
- Disable affected features or endpoints if safe.
- Apply WAF/virtual patching with tailored rules.
- Restrict privileges and network reachability.
- Increase logging/alerting for exploit indicators.
- Check IOCs and hunt for signs of prior exploitation.
- Prepare containment and rollback.
- Assign a patching deadline and owner.

Limitations:
- WAFs may not parse every protocol or encoding.
- Rules can be bypassed or cause false positives.
- Virtual patching does not fix vulnerable code.
- Blocking external endpoints may not block internal paths.
- Detection does not stop a successful exploit.
- A patch may carry compatibility or migration risks.

Document the CVE/advisory, asset version, exploitability, exposure, control tests, false-negative risk, and expiry date. Do not mark a vulnerability as remediated simply because a WAF rule was added.

## 18. Assessing Compensating Controls for Vendors and Dependencies

For third-party services:
- Define shared responsibilities.
- Check contracts/SLAs and support entitlements.
- Request appropriate security evidence or attestations.
- Limit data scope and integration permissions.
- Use private connectivity or allowlists where appropriate.
- Monitor API behavior, latency, and error rates.
- Implement fallbacks or circuit breakers.
- Maintain organization-side audit logs.
- Periodically review vendor risk and subprocessors.

Limitations:
- The organization does not directly control the provider's internals.
- Provider evidence may not cover the organization's specific tenant configuration.
- Allowlists do not protect against compromise inside the provider.
- Circuit breakers protect availability without guaranteeing data correctness.
- Contractual SLAs do not replace technical evidence.
- Fallbacks may introduce data lag or differing semantics.

If vendor controls cannot be verified, document this as uncertainty or dependency risk; do not assume the provider meets requirements solely based on general certifications.

## 19. Assessing Compensating Controls for Change Management

If a legacy system cannot integrate with the change approval platform:
- Require tickets with scope, owner, and rollback plans.
- Require dual approval for critical changes.
- Record commands/sessions or console activity.
- Save before/after configurations.
- Require peer review and change windows.
- Compare drift periodically.
- Perform post-change validation and alerting.
- Restrict direct production access.

Limitations:
- Tickets may be approved retroactively after changes occur.
- Approvers may lack sufficient independence.
- Manual evidence can be missing or altered.
- Snapshots do not always identify who made changes.
- Emergency changes may skip review steps.

Evaluate actual operating behavior, not just whether tickets show Approved status.

## 20. Assessing Compensating Controls for Data Integrity

When standard integrity controls cannot yet be deployed:
- Use checksums or cryptographic hashes for suitable artifacts.
- Compare data against the source of truth.
- Reconcile ledgers and transactions.
- Use append-only audits or immutable logs.
- Enforce schema, constraint, and invariant checks.
- Separate write permissions from approval permissions.
- Monitor anomalous modifications.
- Maintain restore points and replay sources.

Limitations:
- Hashes prove content matches a trusted hash value, not that initial data was accurate.
- Checksums do not prevent actors with write access from altering both data and hashes.
- Reconciliation may detect issues late.
- Append-only logs still depend on admin permissions and retention.
- Snapshot diffs do not always explain business semantics.

Select controls based on the threat model: tampering, accidental corruption, unauthorized changes, and replay attacks have different requirements.

## 21. Checking Independence Between Controls

A set of compensating controls may look strong yet fail together due to a shared dependency.

Check for:
- Same identity provider or directory.
- Same cloud account or organization admin.
- Same network path or DNS.
- Same KMS/key hierarchy.
- Same logging pipeline.
- Same deployment pipeline.
- Same approver.
- Same vendor.
- Same region or power domain.
- Same automation credentials.

For example, VPN, PAM, and alerting all rely on the same identity provider. If the IdP is compromised, an attacker can enter the VPN, use PAM, and alter alert routes. The layers are not as independent as assumed.

Record shared dependencies, failure modes, and plans when those dependencies become unavailable. For critical risks, at least one appropriately independent control path is needed.

## 22. Evaluating Control Design and Control Operation

Control design answers: if implemented properly, can the control reduce the stated risk?

Control operation answers: in practice, is the control executed consistently and correctly?

Example:
- Design: all privileged sessions must go through PAM.
- Operation: are actual sessions routed through PAM with approval, recording, and expiry?

A properly configured policy whose agent is down is a control failure. A process requiring dual approval where approvers share accounts likewise fails its objective.

Evaluate both:
- Design suitability.
- Configuration correctness.
- Coverage.
- Execution frequency.
- Owner accountability.
- Exception handling.
- Monitoring.
- Evidence completeness.
- Failure detection.
- Remediation time.

Do not assess effectiveness solely from design documents or configuration screenshots.

## 23. Evaluating Preventive Control Effectiveness

Preventive controls must be tested under both valid and invalid conditions.

Examples:
- Unauthorized users are denied.
- Expired sessions cannot continue.
- Access outside allowlists is blocked.
- JIT access cannot exceed its duration.
- Backups cannot be deleted without approval.
- Secrets cannot be read by out-of-scope workloads.
- Changes cannot deploy without required approvals.

Test negative cases and bypass paths. If tests only show valid users succeed, they have not proven invalid users are blocked.

Record test scope, expected behavior, actual behavior, log references, and limitations. Do not run destructive tests in production without a safety plan.

## 24. Evaluating Detective Control Effectiveness

Detective controls must catch the right signals within the needed timeframe.

Verify:
- Are events generated?
- Are logs ingested and parsed?
- Do rules match the right events?
- Are alerts routed to the right responders?
- Are acknowledgments recorded?
- How are false positives/negatives evaluated?
- Does detection latency fit the threat window?
- Can an attacker disable or alter telemetry?
- Does evidence exist outside the control boundary?

An alert generated with no recipient or escalation is not a complete detection capability. Measure both time to detect and time to respond.

## 25. Evaluating Corrective Control Effectiveness

Corrective controls must contain impact and return the system to a safe state.

Examples:
- Revoke sessions or tokens.
- Disable accounts.
- Isolate workloads.
- Block network routes.
- Restore configurations.
- Rotate secrets.
- Fail over to a standby region.
- Restore data and reconcile.
- Revoke vendor access.

Check execution permissions, timing, dependencies, and side effects. A token revocation flow might not invalidate cached sessions; an isolation command might block management access too; a failover might cause split-brain if primary fencing is missing.

Do not assess corrective controls merely by the existence of a runbook. Test the actions and recovery paths.

## 26. Evaluating Reliability of Humans and Manual Processes

Manual controls may be necessary when technology lacks support, yet they are prone to omission, delay, or inconsistent execution.

Examine:
- Are executors trained?
- Are procedures clear enough for another on-call responder to follow?
- Are backups available?
- Are checklists and acknowledgments used?
- Is there segregation of duties?
- Is there timestamp and actor evidence?
- Are reminders/escalations in place?
- Could workload cause verification steps to be skipped?
- Are there independent quality checks?

For instance, daily manual log reviews may be insufficient for threats requiring detection within minutes. If a manual control runs only during business hours, assess after-hours coverage.

## 27. Measuring Effectiveness Timing and Response Windows

A control may detect or block an event yet still act too slowly.

Measure:
- Time to prevent or pre-action control delay.
- Time to detect.
- Time to acknowledge.
- Time to contain.
- Time to revoke.
- Time to restore.
- Time to validate.
- Time to notify owners.

Compare against the threat window and business impact. For example, if a token can exfiltrate data within 3 minutes while alerts are reviewed after 30 minutes, detective controls cannot prevent impact. Preventive restrictions or automated containment are required.

## 28. Evaluating False Positives and False Negatives

False positives generate erroneous alerts, causing alert fatigue or disrupting legitimate activity. False negatives miss dangerous behavior.

Assess:
- Tested datasets and scenarios.
- Rule coverage.
- Evasion techniques.
- Thresholds and suppressions.
- Rule update cadence.
- Owner reviews.
- Confirmed alert rate.
- Missed cases in incident history.
- Impact of auto-blocking when rules misfire.

Do not optimize solely for precision or low alert volume. For severe threats, false negatives can be riskier than false positives. Conversely, overly broad auto-blocking can cause outages and turn a detective control into an availability risk.

## 29. Evaluating Bypass and Disabling Potential

For each control, ask:
- Who can turn it off?
- Who can modify policies?
- Can another API/console bypass it?
- Are there local admins or emergency credentials?
- Can log routes or alert rules be altered?
- Does the control detect when it is turned off?
- Is there an independent agent health check?
- Is tamper protection enabled?
- Is there an alert when heartbeats disappear?
- Is there a recovery path when the control plane fails?

A control without tamper detection can be silently disabled by an attacker. Monitor control health as part of service health.

## 30. Evaluating Control Drift Over Time

Compensating controls are frequently configured manually and prone to drift:
- Allowlists go un-updated.
- Temporary accounts are not revoked.
- Alerts get muted.
- Log retention is shortened.
- Session recording is disabled.
- Vendor access does not expire.
- Policies are altered outside the change process.
- Exceptions remain active after remediation completes.

Define drift signals, owners, and review cadences. When drift is detected, a control may shift from effective to degraded or failed. Do not keep an "implemented" status indefinitely without verifying operation.

## 31. Evaluating Failure Modes of the Compensating Control Itself

A compensating control can introduce new risks:
- Bastion outage removes admin access needed for recovery.
- PAM outage slows incident response.
- Misconfigured network allowlists lock out legitimate operators.
- Session recording increases storage and holds sensitive data.
- Auto-blocking generates false-positive disruptions.
- Dual approval slows emergency changes.
- Backup copies expand the attack surface.
- Manual reviews create staffing bottlenecks.
- WAF rules mistakenly block business traffic.
- Extra proxies become single points of failure.

Evaluate availability, performance, security, privacy, and recoverability of the control itself. Separate fallbacks may be needed, provided fallbacks do not inadvertently bypass the control objective.

## 32. Examining Risk Transfer and Side Effects

Measures that reduce one risk can increase another.

Examples:
- Increasing logging aids investigation but may collect excessive sensitive data.
- Tighter network blocking reduces exposure but can hinder failover.
- Mandatory approvals reduce unauthorized changes but can slow containment.
- Strong encryption protects confidentiality, yet missing key recovery causes availability loss.
- Rate limiting reduces abuse but can block valid traffic during recovery.
- Increasing backup copies improves recovery but widens data access exposure.

Document trade-offs and owners for each new risk. Do not evaluate compensating controls on a single security attribute alone.

## 33. Analyzing Residual Risk

Residual risk is the risk remaining after accounting for controls that are actually operating. Do not subtract an arbitrary percentage from inherent risk without basis.

A qualitative approach:
- Likelihood: probability the scenario occurs under current conditions.
- Impact: severity of impact if it occurs.
- Exposure: scope of affected assets/users/data paths.
- Control effectiveness: evidenced reduction in likelihood or impact.
- Uncertainty: degree of missing information on threats, controls, or dependencies.
- Duration: how long the temporary measure exists.
- Detectability/recoverability: ability to detect and recover.

The organization's likelihood-impact matrix may be used. Record the methodology, scale, assumptions, and assessors. Do not mix scores from different frameworks without mapping.

### Qualitative Matrix Example

| Likelihood | Impact | Reference Result |
|---|---|---|
| Low | Low | Low |
| Low | High | Medium or High depending on risk appetite |
| Medium | Medium | Medium |
| High | Medium | High |
| High | Critical | Very High |

This matrix is illustrative only. Organizations must use an approved risk methodology with concrete definitions for each level.

## 34. Distinguishing Likelihood Reduction vs. Impact Reduction

Some controls make events less probable; others do not stop the event but limit consequences.

Examples:
- JIT access reduces how long privileged access exists.
- Network segmentation reduces lateral movement capability.
- Data minimization reduces the volume of data exposed.
- Immutable backups reduce ransomware impact on recovery copies.
- Alerting and incident response reduce attacker dwell time.
- Restore rehearsals reduce outage duration.

When calculating residual risk, specify whether the control affects likelihood or impact. Do not claim a detective control reduces compromise probability if it only detects after compromise occurs.

## 35. Assessing Uncertainty and Confidence

A risk assessment may carry a score yet have low confidence due to missing evidence.

Document:
- Is threat intelligence relevant?
- Is the asset inventory complete?
- Has coverage been measured or only estimated?
- Are control tests representative of production?
- Are there independent logs?
- Have dependencies been verified?
- Are there untested assumptions?
- Are results outdated relative to the current architecture?

Confidence can be categorized as high, medium, or low per internal methodology. Low confidence does not automatically make likelihood low. When uncertainty is high and impact is severe, use more conservative assessments or defer the decision.

## 36. Considering Risk Appetite and Risk Tolerance

Risk appetite is the overall level of risk an organization is willing to pursue or retain to achieve objectives. Risk tolerance sets specific bounds around an activity or metric.

Examples:
- Tolerating degraded reporting for 4 hours.
- Zero tolerance for losing confirmed transactions.
- Zero tolerance for unaccountable administrative access.
- Permitting a legacy control exception for 30 days with verified PAM and monitoring.

Thresholds must be approved and tied to business impact. Do not infer risk appetite merely because teams accepted similar exceptions in the past.

## 37. Assessing Risk Over Exception Duration

A compensating control may suffice for a few days yet become unsuitable over months:
- The threat landscape shifts.
- Accounts and dependencies grow.
- Owners change teams.
- Policies drift.
- Vendors change.
- Data volume or business criticality increases.
- Control debt accumulates.
- Personnel forget temporary procedures.

Risk must be evaluated across the entire life of the exception, not only on approval day. Periodic and trigger-based reviews may be required. Upon expiration, exceptions must move to expired/renewal/revoked per policy rather than continuing automatically.

## 38. Defining Conditions and Duration of Compensating Controls

Each temporary control requires:
- Start date and expiration date.
- Asset, user, and environment scope.
- Protected control objective.
- Owner and operator.
- Approval authority.
- Initial test evidence.
- Monitoring and alerting.
- Review cadence.
- Triggers requiring stop or heightened protection.
- Remediation plan and milestones.
- Conditions for closing the exception.

Do not use durations like "until possible" or "temporary" without specific dates. Renewals must rest on fresh assessments and updated evidence, not just extending a ticket.

## 39. Setting State-Transition Triggers

Triggers must be predefined:
- Control agent loses heartbeat.
- Alert route stops working.
- Coverage drops below threshold.
- Credentials exposed or signs of compromise.
- New bypass path discovered.
- Vendor alters access model.
- Service moves to a more critical tier.
- Data classification changes.
- Incident shows the control failed to detect or prevent the scenario.
- Remediation misses a milestone.
- Exception approaches expiration.

When triggered, actions may include suspending access, disabling features, throttling traffic, increasing monitoring, switching to manual approval, or halting deployments. Specific actions must be documented in runbooks and tested.

## 40. Planning Root-Cause Remediation

Compensating controls should accompany a plan to restore standard controls when that is the long-term goal.

A remediation plan includes:
- Root cause of the control gap.
- Target state.
- Technical milestones.
- Dependencies and owners.
- Change windows.
- Tests and acceptance criteria.
- Rollback plans.
- Security/privacy reviews.
- Budget or capacity.
- Completion date.
- How to retire the compensating control.

Do not close remediation solely because an alternate control was deployed. If the original goal is MFA, evidence that MFA is enabled and enforced across full scope is required before removing PAM restrictions if those are still needed.

## 41. Compensating-Control Assessment Workflow

A practical workflow:

1. Record the control gap and original requirement.
2. Define the risk scenario and asset scope.
3. Define the control objective.
4. List the primary control and why it is unmet.
5. Propose compensating controls.
6. Map controls to threat paths and failure modes.
7. Evaluate coverage, independence, and bypass resistance.
8. Inspect design and operation.
9. Execute tests and collect evidence.
10. Evaluate side effects and dependencies.
11. Calculate residual risk and confidence.
12. Define conditions, triggers, and expiry.
13. Assign remediation owner and due date.
14. Submit to the proper approval authority.
15. Monitor, review, and retest.
16. Close the exception once standard controls are verified or risk is addressed by a new decision.

If any step lacks evidence, mark it pending or inconclusive. Do not mark effective merely because it passed design review.

## 42. Roles and Authority

| Role | Responsibility |
|---|---|
| Service owner | Accountable for operational risk of the service |
| Control owner | Designs, operates, and provides evidence for the control |
| Risk owner | Accountable for managing the risk scenario |
| Security reviewer | Evaluates threats, control strength, and bypasses |
| Platform/technical owner | Confirms feasibility, dependencies, and failure modes |
| Data owner | Evaluates data impact, retention, and integrity |
| Business owner | Defines impact and acceptable disruption levels |
| Compliance/legal | Verifies mandatory obligations where relevant |
| Risk acceptor | Accepts residual risk per authority |
| Internal assurance/audit | Conducts independent review per mandate |
| Remediation owner | Executes the root-cause remediation plan |

The person proposing a control should not be the sole evaluator of effectiveness and acceptor of residual risk. Segregate duties according to organizational size and policy.

## 43. Segregation of Duties and Approval

Approval must correspond to risk level, not merely reporting hierarchy or ticket creator.

Define:
- Who proposes the exception.
- Who verifies scope and evidence.
- Who evaluates residual risk.
- Who approves compensating controls.
- Who accepts the risk.
- Who executes the change.
- Who confirms the control is operating.

For high-impact changes, require independent approval or dual control. Emergency paths may shorten steps but must include retrospective review and time limits.

Do not treat a requester's manager clicking Approve as sufficient if policy requires risk owner or business owner acceptance.

## 44. Managing Exceptions and Risk Acceptance

Exception records must contain:
- Exception ID.
- Missing control requirement.
- Reason and root cause.
- Service/asset/data scope.
- Risk scenario.
- Primary control and gap.
- Compensating controls.
- Evidence and test results.
- Residual risk.
- Confidence/uncertainty.
- Risk owner and risk acceptor.
- Approval reference.
- Start/expiry/review dates.
- Remediation milestones.
- Triggers and stop conditions.
- Status and closure evidence.

Risk acceptance must be an informed decision. Acceptors need visibility into impact, limitations, duration, alternatives, and revocation conditions.

Do not use risk acceptance to legitimize prohibited behavior or non-waivable legal obligations.

## 45. Emergency Compensating Controls

During an incident, temporary measures may be needed for service recovery or containment:
- Disabling an exploited endpoint.
- Restricting access through a bastion.
- Enabling manual approvals.
- Revoking credentials and issuing temporary ones.
- Shifting traffic to degraded mode.
- Pausing an integration.
- Increasing logging or isolating workloads.

Emergency controls require:
- Authorized activators.
- Triggers and scope.
- Short, explicit duration.
- Effectiveness verification methods.
- Notification channels.
- Logging/auditing.
- Rollback conditions.
- Retrospective approval/review.
- An owner to restore baseline state.

Do not allow emergency exceptions to persist post-incident without review. Once stabilized, re-evaluate residual risk and replace with long-term controls.

## 46. Testing Compensating Controls

Tests must answer whether controls meet objectives under threat scenarios.

Test types:
- Configuration review.
- Access-path testing.
- Negative authorization testing.
- Network reachability testing.
- Session lifecycle testing.
- Alert injection/simulation.
- Incident response drills.
- Restore/failover exercises.
- Log integrity and completeness checks.
- Tabletop exercises.
- Controlled adversarial/bypass testing.
- Sampling reviews of transactions or changes.

Test plans require scope, preconditions, expected results, test identities, safety controls, evidence, and owners. Do not test bypasses or exploits in production without approval and safe boundaries.

### Testing Preventive Controls

- Attempt access from unauthorized sources.
- Test expired accounts.
- Test sessions past expiry.
- Attempt actions without approval.
- Attempt direct endpoint access bypassing the gateway.
- Verify requests are denied and logged.

### Testing Detective Controls

- Generate marked test events.
- Verify telemetry ingestion.
- Verify rules fire alerts.
- Measure delivery time to on-call.
- Confirm acknowledgment and escalation.
- Verify logs are neither missing nor altered.

### Testing Corrective Controls

- Revoke test sessions.
- Disable test identities.
- Isolate test workloads.
- Restore test configurations.
- Verify safe state post-action.
- Confirm legitimate flows are not disrupted.

## 47. Evidence Proving Effectiveness

Evidence must tie to control objectives and test cases:
- Policy/configuration references.
- Access inventories and coverage reports.
- Test plans and results.
- Negative test logs.
- Alert/notification timelines.
- Session recording references.
- Change approvals and audit records.
- Monitoring dashboards.
- Incident drill reports.
- Restore/recovery results.
- Exception reviews.
- Owner attestations backed by evidence.
- Independent reviews if required.

A screenshot can prove configuration at a point in time, not continuous control operation. Logs can prove one event, not coverage across all paths. Evidence must indicate source, timestamp, scope, collector, and limitations.

## 48. Evaluating Evidence Integrity and Provenance

For critical evidence:
- Record originating source.
- Record timestamp and timezone.
- Record actor/service identity.
- Tag service, environment, and policy version.
- Use access-controlled storage.
- Protect against unauthorized alteration.
- Record hashes/checksums when appropriate.
- Maintain audit trails for read/export/change.
- Apply retention and legal holds.
- Redact secrets and unnecessary personal data.

Hashes do not prove content accuracy or completeness; they only help detect changes relative to a trusted hash value. Evidence from a potentially compromised system should be cross-checked against independent sources where available.

## 49. Monitoring Control Effectiveness in Operations

After approval, monitor:
- Control enabled/healthy state.
- Coverage across assets/users/environments.
- Policy drift.
- Failed enforcement.
- Alert delivery and acknowledgment.
- Bypass attempts.
- Exception age.
- Overdue reviews.
- Remediation milestones.
- Test success/failure.
- Related incidents.
- Residual risk trends.

A compensating control adds value only while operating and scope remains unchanged. If an agent stops sending heartbeats, stop reporting it as effective until re-verified.

## 50. Assessment Example: Legacy Admin Interface Without MFA

**Situation:** A legacy admin application does not support MFA. It remains needed for operations while replacement is planned.

**Control objective:** Only verified and authorized individuals can perform administrative actions; privileged actions must have accountability and be investigable.

**Threat scenario:** An attacker obtains an operator's password and accesses the admin interface to alter production configs or read data.

**Proposed compensating controls:**
- Block direct access from the internet and user subnets.
- Allow routing only via a privileged access gateway.
- Use individual identities and PAM-managed credentials.
- Grant ticket-based JIT access with short durations.
- Require second-person approval for sensitive actions.
- Record sessions and command audits.
- Alert on anomalous logins, after-hours sessions, and critical changes.
- Periodically review access lists.
- Maintain emergency session and credential revocation procedures.

**Limitation checks:**
- Verify all admin endpoints and APIs route through the gateway.
- Check local and service accounts.
- Test access from unauthorized networks.
- Test expired sessions and revocation.
- Check who can alter gateway policies.
- Test alert routes when the logging platform fails.
- Verify recordings are retrievable.
- Verify emergency access has auditing and expiry.

**Residual risk:** Passwords remain the authentication factor at the legacy app; users could be phished; the gateway/PAM or operator endpoints could be compromised; session recording primarily aids investigation rather than blocking all actions.

**Operating conditions:** Exception valid for 30 days, reviewed weekly, no direct access allowed, mandatory JIT, dual approval for production changes, and tested alerts. If PAM, gateway, or alert routes lose effectiveness, legacy access is suspended per runbook.

**Remediation:** Upgrade the app to support MFA or replace it with a new system. Close the exception only after MFA is enforced across full scope, negative tests pass, and legacy accounts are revoked.

This example shows multiple controls can substantially reduce risk without claiming full equivalence to phishing-resistant MFA.

## 51. Assessment Example: Non-Immutable Backups

**Situation:** Production backups currently reside in the same cloud organization, and delete permissions remain with the platform admin group. Immutable storage is not yet fully deployed.

**Risk scenario:** An attacker compromises production admin privileges and deletes both primary data and backups, preventing recovery after ransomware or destructive changes.

**Control objective:** Maintain recovery copies that cannot be deleted or altered without authorization during the required retention window.

**Compensating controls:**
- Separate backup account/project and credentials.
- Segregate backup creation permissions from delete permissions.
- Require dual approval for retention/delete changes.
- Copy backups to another region/account.
- Alert on deletes, retention changes, or replication failures.
- Run periodic restore tests.
- Maintain independent catalogs and key references.

**Limitations:**
- The same organization admin may still control both accounts.
- Dual approval could face collusion or emergency bypass.
- Alerts may arrive after backups are deleted.
- Copies may contain already-compromised data.
- Restore tests might not exercise ransomware recovery.

**Residual risk and decision:** If an attacker holds organization-wide rights, copies may still be affected. Immutable retention or an isolated recovery account should be considered before accepting long-term risk. Exceptions must be time-bound, document remaining permissions, and include independent restore tests.

## 52. Assessment Example: Missing Audit Logs from a Dependency

**Situation:** A managed service does not provide granular audit details for certain tenant administrative actions.

**Compensating controls:**
- Collect cloud control-plane logs.
- Force all changes through deployment/change workflows.
- Save before/after configuration snapshots.
- Restrict vendor support access.
- Alert on state drift.
- Review provider activity reports on schedule.
- Log support cases and approvals.

**Limitations:**
- Internal provider actions cannot be observed.
- Snapshots do not identify exact actors or sequences.
- Changes can occur between two snapshots.
- Provider reports may be delayed or incomplete.

If auditability is mandatory, verify whether alternative log levels are acceptable. If not, changing service tier/provider or restricting data types and business usage may be necessary.

## 53. Example Compensating-Control Assessment Record

The YAML example below illustrates structure. Values are hypothetical; real records must use organizational IDs, owners, targets, and evidence.

~~~yaml
control_assessment:
  id: CCA-2026-014
  service_id: legacy-admin-service
  environment: production
  control_gap:
    requirement_id: IAM-MFA-01
    description: Legacy admin endpoint does not enforce MFA
    reason: Application replacement is in progress
    scope:
      endpoints:
        - admin-console
      identities:
        - operator-role
  risk:
    scenario_id: RISK-PRIV-07
    threat: stolen_operator_credential
    impact: unauthorized_production_change
    inherent_rating: high
    methodology_version: risk-method-v2
  objective:
    id: OBJ-ADMIN-ACCESS-01
    statement: Only approved operators can perform privileged actions
  compensating_controls:
    - id: CC-PAM-01
      type: preventive
      description: JIT access through privileged gateway
      owner: platform-security
      coverage: all_admin_sessions
      test_ref: TEST-PAM-NEGATIVE-014
    - id: CC-LOG-02
      type: detective
      description: Session recording and privileged action alert
      owner: security-operations
      coverage: privileged_sessions
      test_ref: TEST-ALERT-014
  assessment:
    design_result: adequate_with_limitations
    operating_result: tested
    bypass_test: passed
    dependency_review: shared_identity_provider
    limitations:
      - Application password remains a single factor
      - Session recording does not prevent all misuse
    residual_rating: medium
    confidence: medium
  governance:
    risk_owner: legacy-service-owner
    risk_acceptor: technology-risk-authority
    approval_ref: RISK-APPROVAL-2026-014
    effective_at: "2026-12-01T00:00:00Z"
    expires_at: "2026-12-31T23:59:59Z"
    review_at: "2026-12-08T00:00:00Z"
  remediation:
    target_state: enforce_mfa_or_retire_legacy_service
    owner: application-modernization
    due_date: "2026-12-30"
    ticket_ref: MOD-2048
  status: active
~~~

Do not mark status active or residual rating medium before assessment and approval finish. Fields and values must conform to internal governance schemas.

## 54. Runbook When a Compensating Control Loses Effectiveness

1. Identify affected control ID, service, and scope.
2. Inspect failure signals: heartbeat, policy drift, failed enforcement, or alert outage.
3. Determine when the control may have lost effectiveness.
4. Assess exposed threat paths and affected assets.
5. Notify service owner, control owner, and risk owner.
6. Apply predefined stop conditions: suspend access, disable feature, isolate path, or throttle traffic.
7. Use approved fallbacks if available.
8. Preserve logs and evidence for investigation.
9. Re-verify the control after remediation with appropriate tests.
10. Re-evaluate residual risk and exception expiry.
11. Obtain a new decision if initial approval conditions no longer hold.
12. Record the incident, remediation, and retest.

Do not continue treating a control as effective without evidence it has resumed operating. If control restoration cannot occur within defined timeframes, execute containment or halt operations per authority.

## 55. Runbook When a Bypass Path Is Discovered

1. Record the path, actor, endpoint, and timestamp.
2. Identify which controls were bypassed and which objectives are affected.
3. Inspect access logs, network flows, sessions, and configurations.
4. Assess for signs of compromise or misuse.
5. Block the path under change/incident authority.
6. Check similar paths and related accounts.
7. Revoke sessions/credentials if necessary.
8. Verify valid recovery paths are not disrupted.
9. Update threat models and coverage maps.
10. Re-run bypass tests.
11. Re-evaluate residual risk and exception status.
12. Record remediation owner, deadline, and evidence.

Do not close only the single discovered endpoint if other APIs, service accounts, or vendor routes share the same gap.

## 56. Runbook for Exception Review and Renewal

1. Check expiry and review dates.
2. Verify whether the control gap persists or has been remediated.
3. Gather operational evidence since the last review.
4. Inspect incidents, bypasses, drift, and threat changes.
5. Evaluate current coverage and dependencies.
6. Recalculate residual risk and confidence.
7. Check remediation milestones.
8. Determine if safer alternatives exist.
9. Propose close, renew, restrict, suspend, or revoke.
10. Submit to the proper risk acceptor.
11. Record approval and new expiry if renewal is granted.
12. Update dashboards and ORR evidence.

Do not auto-renew. Without approval prior to expiry, execute the policy default state—typically suspending or switching to a safer alternative.

## 57. Assessing When Standard Controls Are Restored

Once the primary control is deployed:
- Verify scope covers all assets and identities.
- Test positive and negative cases.
- Verify policy enforcement across all endpoints.
- Check logging, alerting, and failure behavior.
- Confirm user/service account migration.
- Check rollback and emergency access.
- Update the threat model.
- Assess residual risk post-change.
- Revoke unnecessary temporary permissions or configs.
- Close the exception with evidence and approval.

Do not disable compensating controls immediately upon enabling the primary control without verifying migration and coverage. Some additional layers may be retained if they continue providing defense-in-depth value.

## 58. Metrics for Tracking Compensating Controls

Useful metrics:
- Open control gaps by severity.
- Active and expired exceptions.
- Median and maximum exception age.
- Percentage of exceptions with owner and expiry.
- Percentage of tested compensating controls.
- Coverage by asset and risk weight.
- Control drift rate.
- Control health/heartbeat.
- Detection and response times.
- Bypass attempts and bypass test findings.
- Overdue remediation milestones.
- Residual risk distribution.
- Renewal/revocation rates.
- Incidents tied to control gaps.
- Percentage of exceptions closed with evidence.

Do not optimize by reducing exception counts on a dashboard merely through renaming or splitting records. The goal is to reduce actual risk and control-gap duration.

## 59. Common Mistakes

**Treating additional controls as equivalent to primary controls.** Firewalls do not replace MFA; logging does not prevent access. Map each control to specific objectives.

**Evaluating design only.** Configurations can be right while agents are off or alerts go unreceived. Verify operation and evidence.

**Not hunting for bypass paths.** Secondary endpoints or service accounts can bypass entire protective layers. Check every access route.

**Controls sharing a single identity dependency.** One compromise can disable multiple layers at once. Build dependency and failure-domain maps.

**Relying solely on alerts for prevention.** Alerts may arrive after impact has occurred. Measure detection/response windows and add preventive controls where needed.

**No time bounds.** Temporary measures become permanent states. Set expiry, reviews, and remediation milestones.

**Accepting residual risk without authority.** A service owner may lack authority to accept that risk level. Check the authority matrix.

**Skipping false-negative testing.** Rules pass simple tests yet get bypassed in real conditions. Run safe negative/adversarial tests.

**Ignoring side effects.** New controls can create single points of failure or slow incident response. Assess availability and recoverability.

**Using screenshots as sole evidence.** Captures prove configuration at a point in time, not continuous operation. Use telemetry, test results, and audit records.

**Renewing exceptions out of habit.** Threat landscapes and evidence may have shifted. Review afresh against current data.

**Closing exceptions when remediation is still planned.** Close only after standard controls are enforced and tested.

## 60. Required Evidence in ORR

| Evidence | What Must Be Proven |
|---|---|
| Risk scenario/register | Asset, threat, vulnerability, impact, and scope |
| Control requirement | Objective and primary control to satisfy |
| Control gap record | Rationale, scope, and duration unmet |
| Compensating-control mapping | Substitute/additional controls and protected objectives |
| Coverage analysis | Covered assets, identities, endpoints, and paths |
| Threat path/bypass analysis | Access paths, evasion, and shared dependencies |
| Design assessment | Whether control design is suitable |
| Operating evidence | Control actually operates in the environment |
| Test report | Positive, negative, bypass, and failure-mode results |
| Monitoring/alert evidence | Health, drift, detection, and acknowledgment |
| Residual risk assessment | Likelihood, impact, uncertainty, and rationale |
| Approval/risk acceptance | Proper risk owner and authority |
| Exception expiry/review | Expiration date, review cadence, and triggers |
| Remediation plan | Target state, owner, due date, and milestones |
| Runbook | Control failure, bypass, and emergency handling |
| Retest/closure evidence | Standard control restored or risk changed |

ORR must verify evidence ties to the exact service, environment, release, and scope. A policy or test report from another environment does not prove production control operation.

## 61. Readiness Checklist

| Question | Acceptable Condition |
|---|---|
| Is the risk scenario clear? | Includes asset, threat, weakness, event, and impact |
| Is the control objective defined? | Specific, measurable protective outcome |
| Is the primary control gap documented? | Includes requirement, scope, and rationale |
| Do compensating controls map to objectives? | Clearly distinguishes substitute vs. additional |
| Is coverage measured? | Asset/path/user and risk-weighted coverage |
| Are bypass paths analyzed? | Covers endpoints, APIs, service accounts, and emergency paths |
| Are shared dependencies assessed? | Includes failure-domain analysis |
| Is control design suitable? | Includes threat mapping and rationale |
| Is control operation tested? | Positive/negative tests and evidence |
| Do detective controls have response paths? | Alerts reach the right owner with acknowledgment |
| Are the control's own failure modes clear? | Stop conditions and fallbacks defined |
| Are side effects evaluated? | Availability, privacy, and recovery impacts covered |
| Is residual risk recalculated? | Includes likelihood, impact, and uncertainty |
| Does the risk acceptor hold proper authority? | Approval record present |
| Do exceptions have expiry and reviews? | Specific dates and triggers |
| Does remediation have an owner and milestones? | Due date and retest criteria |
| Is evidence trustworthy? | Source, timestamp, scope, and integrity |
| Does ORR have sufficient evidence? | Mapping, tests, risk, approval, and decision |

If a control gap has severe impact, compensating controls are untested, or residual risk exceeds risk appetite, readiness cannot be concluded solely from having logged an exception.

## 62. Completion Criteria for Compensating-Control Assessment

The assessment can be considered complete when:

- Risk scenario, asset scope, threat paths, and impact are clearly described.
- Control objectives and primary controls are identified.
- Reasons standard controls are unmet are documented.
- Compensating controls are classified as substitute or additional.
- Mapping shows whether controls reduce likelihood, reduce impact, or aid detection/response.
- Coverage, bypass resistance, and shared dependencies are checked.
- Design suitability and operating effectiveness are evaluated separately.
- Positive, negative, failure-mode, and bypass tests have appropriate evidence.
- False positives, false negatives, and response windows are examined.
- Side effects, privacy, availability, and recoverability are evaluated.
- Residual risk and confidence are determined under approved methodology.
- Risk appetite/tolerance and authority are verified.
- Exceptions include scope, owner, approval, expiry, review, and stop triggers.
- Remediation plans include milestones, due dates, and retest criteria.
- Monitoring detects control drift or loss of effectiveness.
- Runbooks prescribe actions when controls fail, are bypassed, or expire.
- ORR retains evidence, decisions, and remaining risk.

Only when the team can explain exactly which risk is reduced, what evidence proves the control operates, which paths remain exploitable, what conditions invalidate the control, and who bears responsibility for accepting residual risk within a defined term does the readiness decision stand on a defensible, auditable foundation.
