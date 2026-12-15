# Operational Safety

Within the **Security Objectives** chapter, **operational safety** (in the context of operating digital systems) is the capability to organize and run systems so that routine operations, changes, errors, and incidents do not push the system into a state causing security consequences beyond accepted risk levels. This objective requires maintaining necessary security controls across deployment, configuration, monitoring, incident response, and recovery.

For example, an online learning platform may protect data well during software development yet still face exposure if a new release accidentally opens an admin API publicly, old accounts go unrevoked, alerting stops working, or backups fail to restore. These events occur **during operations**, so they belong in security objectives and evidence-based assurance programs.

This lesson belongs to the **SECURITY_SECURITY_ASSURANCE** module: building arguments and evidence to confirm systems meet security objectives—from risks, requirements, and security controls to testing, audits, finding remediation, and continuous improvement across development and operations.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Explain the meaning and scope of operational safety, distinguishing it from availability, reliability, and functional safety.
2. Translate operational hazards into **specific security objectives**, **acceptance criteria**, and **security controls**.
3. Design controls for configuration changes, privilege management, vulnerability management, monitoring, response, and recovery.
4. Select appropriate evidence to confirm **design**, **implementation**, and **operating effectiveness** of controls.
5. Maintain assurance as systems, people, data, vendors, and risk levels evolve.

## 2. Understanding "Operational Safety" Correctly

### 2.1. Scope of the Objective

In this lesson, operational safety refers to **security during runtime and system administration**: preventing actions or events that cause loss of security control, detecting deviations, containing impact, handling incidents, and returning the system to a verified state.

Typical activities include:

- **Routine operations:** managing access permissions, secrets, configurations, versions, resources, and data.
- **Changes:** deploying applications, modifying infrastructure, security policies, encryption keys, vendors, or network routes.
- **Monitoring:** tracking security events, attack indicators, detection degradation, and control health.
- **Incidents:** isolating affected components, preserving evidence, fixing vulnerabilities, and notifying per applicable obligations.
- **Recovery:** restoring services and data, verifying integrity, preventing re-intrusion, and capturing lessons learned.

The goal is not a promise of "zero errors ever." The realistic goal is **reducing the probability of deviations**, **detecting promptly**, **limiting blast radius**, and **recovering under control**, backed by enough evidence to verify each claim.

### 2.2. Comparing Related Concepts

| Concept | Core Question | Example |
|---|---|---|
| **Operational safety in security** | During operations or incident handling, does the system keep security risk within accepted bounds? | A misconfigured network policy deployment is detected and blocked before serving users |
| **Availability** | Can authorized users access functions/data when needed? | The API continues serving requests within SLO limits |
| **Reliability** | Does the system consistently perform its intended function? | Data processing jobs complete accurately with low error rates |
| **Resilience / recoverability** | After faults or attacks, can the system withstand disruption and return to desired state? | Clean data is restored and services reopen only after verification |
| **Functional safety** | Could a system failure endanger human life or the physical environment? | An equipment controller transitions to a safe state by design |

These concepts overlap. For example, a ransomware attack breaks availability and can destroy recoverability. Yet a **running service** is not necessarily **running safely**: a publicly exposed endpoint may show high availability while leaking data.

In systems affecting health, industrial machinery, or critical infrastructure, **human and environmental safety** must be evaluated alongside domain-specific safety requirements. Never automatically assume "block all access" is the safest security action in every context.

### 2.3. Linking to CIA and Risk Governance Principles

Operational safety helps uphold:

- **Confidentiality:** limiting data exposure during config changes, access provisioning, or log handling.
- **Integrity:** preventing unauthorized edits and verifying data, builds, and configs post-incident.
- **Availability:** preventing outages, restoring services, and controlling risk during system transitions.
- **Accountability / traceability:** tracing who made a change, when, under what approval, and with what result.

An operational action may optimize one objective while raising risk to another. Locking a suspected compromised account protects data yet may lock out incident responders; opening emergency access aids recovery yet introduces abuse risk. Decisions must weigh threat models, impact, approval roles, and compensating controls.

## 3. Turning Operational Hazards into Verifiable Objectives

A statement like **"the system is operated safely"** is too broad to test. Build this chain:

~~~mermaid
flowchart TD
    A["Operational assets and processes"] --> B["Threat events, errors, and impacts"]
    B --> C["Risk assessment and acceptance level"]
    C --> D["Operational security objectives"]
    D --> E["Pass criteria and controls"]
    E --> F["Testing and monitoring"]
    F --> G{"Evidence sufficient and passing?"}
    G -->|Yes| H["Scoped assurance conclusion"]
    G -->|No| I["Finding, remediation, and retest"]
    I --> E
    H --> J["Monitor changes and reassess"]
    J --> B
~~~

A sound objective must specify:

1. **Target:** which system, environment, data category, or account group?
2. **Desired behavior:** what must be prevented, detected, logged, handled, or restored?
3. **Conditions:** routine operations, production changes, misconfigurations, or specific incidents?
4. **Evaluation criteria:** based on which tests, coverage, timeframes, and pass conditions?
5. **Owner and validity period:** who is accountable, and over what period?

For example, replace "backups are secure" with: **"In-scope production learning data is backed up per policy with failure alerts; backups are protected, and restore drills prove approved RPO/RTO targets are met."**

### 3.1. Illustrative Set of Objectives

The thresholds and cadences below are **examples of internal policy**, not universal mandates from ISO, NIST, or every audit program.

| ID | Operational Safety Objective | Verifiable Criteria |
|---|---|---|
| OPS-01 | Controlled production changes | All in-scope changes carry proper tickets/approvals; deployed via tested pipelines with rollback capability |
| OPS-02 | Privileged access protection | Admin accounts follow least privilege with appropriate auth; privileges reviewed/revoked per policy |
| OPS-03 | Critical security event detection | Required log sources are collected; high-priority alerts reach the right responders within internal SLAs |
| OPS-04 | Risk-based vulnerability handling | In-scope vulnerabilities are inventoried, triaged, patched/mitigated, and re-verified |
| OPS-05 | Reliable data recoverability | Backups are monitored and protected; restore tests prove recovery criteria for critical systems |
| OPS-06 | Accountable incident response | On-call roles, escalation workflows, containment actions, evidence preservation, and tested plans exist |
| OPS-07 | Reduced dependency impact | Critical dependencies are identified, monitored, and backed by contingency plans for provider outages |

Assign an owner, scope, risk level, and policy version to each objective. Some criteria may require **full coverage**, while others use **sampling**; clearly document how results are interpreted.

## 4. Common Operational Risks

### 4.1. Misconfigurations and Uncontrolled Changes

While opening a firewall rule to fix a connectivity issue, operators might accidentally expose an admin port to the Internet. During a release, a feature flag or environment variable might disable authorization checks.

**Consequences:** data exposure, unauthorized modification, expanded attack surface.  
**Related controls:** Infrastructure as Code (IaC), pre-deploy policy checks, code review/approval, environment separation, post-deploy verification, drift detection, rollback.  
**Evidence:** change diffs, pipeline runs, approval tickets, live production config state, and verification logs.

### 4.2. Accumulated or Abused Access Privileges

Staff who changed roles retain admin privileges, service accounts hold long-lived tokens, emergency accounts go unmonitored, or one group can both create and self-approve changes.

**Controls:** least privilege, separation of duties where suitable, provisioning/revocation lifecycle, strong authentication, time-bound privilege elevation, and privileged session monitoring.

### 4.3. Unpatched Vulnerabilities and Unmanaged Assets

A library has a published vulnerability without an owner, a staging server remains exposed to public networks, or an image running in production is absent from asset inventories.

**Controls:** asset and version inventories, vulnerability advisory tracking, prioritization by exploitability and impact, post-patch verification, and time-bound exception governance.

### 4.4. Degraded Monitoring

An application changes log formats without updating detection rules; an agent stops shipping events; alert fatigue causes responders to miss critical signals.

**Controls:** log pipeline health checks, synthetic test events, detection rule tuning, priority triage, and verified shift handoffs and escalations.

### 4.5. Backups Exist but Cannot Restore

Backup jobs keep running yet capture only partial data; backups get encrypted by ransomware alongside primary systems; restoration lacks decryption keys or takes too long.

**Controls:** scoping data to protect, isolated least-privilege backups, failure alerts, integrity checks, and scenario-based restore drills.

### 4.6. Incident Response Introduces New Risk

Responders wipe logs before investigation, grant temporary broad permissions and forget to revoke them, or bring systems back online before the intrusion root cause is fixed.

**Controls:** runbooks, clear roles and authority, evidence preservation, pre-reopen verification gates, post-incident reviews, and emergency access governance.

## 5. Control Layers in the Operational Lifecycle

A complete operational safety program spans **prevention**, **detection**, **response**, **recovery**, and **learning from outcomes**.

| Layer | Purpose | Examples | Verification Question |
|---|---|---|---|
| Preventive | Reduce likelihood of faults occurring | RBAC, MFA, policy-as-code, change reviews, secrets management | Do controls cover the right access paths and change types? |
| Detective | Spot deviations and anomalies | Audit logs, alerts, drift detection, health checks | Do generated events appear and route to the right destination? |
| Responsive | Limit blast radius and contain incidents | Isolate workloads, revoke tokens, coordinate incident response | Can on-call staff execute the right steps in realistic scenarios? |
| Recovery | Return to a verified state | Restore, redeploy from trusted artifacts, rotate secrets | Does recovery preserve integrity and meet time/data targets? |
| Improvement | Prevent recurrence and update assurance | Root cause analysis, retesting, threat model updates | Was the finding genuinely closed with fresh evidence? |

### 5.1. Designing a Safe Production Change Workflow

A standard change flow might include:

1. **Proposal:** describe purpose, impacted systems, data, configurations, and owner.
2. **Risk analysis:** assess impact on IAM, secrets, networking, data, logging, backups, and other controls.
3. **Review and checks:** peer review, IaC/secrets/dependency scans, functional tests, and relevant security criteria tests.
4. **Risk-appropriate approval:** define who can authorize deployment and who owns post-deploy verification.
5. **Observable deployment:** watch logs, metrics, policy status, anomalous errors, and post-deploy drift.
6. **Rollback / recovery:** define clear rollback triggers; if rollback is unsafe, prepare forward-fix or containment plans.
7. **Closure:** archive artifact version, deployment outcome, anomalies, and verification checks for key objectives.

Not every change needs identical ceremony. Updating UI copy can use lighter review than modifying admin permission policies. **Emergency changes** must still record rationale, appropriate approval, evidence, and post-stabilization review.

### 5.2. Keeping Access Within Controllable Bounds

Design checkpoints:

- **Individual identities:** prohibit shared day-to-day operator accounts; clearly identify workloads/service accounts.
- **Least privilege:** assign permissions by role, task, and environment; avoid global privileges unless required.
- **Appropriate authentication:** MFA for privileged human actions where feasible; workloads use machine auth and short-lived credentials where supported.
- **Lifecycle processes:** approved provisioning, role updates, revocation when unneeded, and periodic access reviews.
- **Emergency access:** break-glass accounts with strict usage conditions, logging, alerting, and post-use review.
- **No sensitive leakage:** keep tokens/passwords out of logs, screenshots, and tickets; govern evidence read access.

An account having MFA **does not automatically** prove its privileges are valid. Assurance must verify **right identity**, **right privileges**, and **right usage**.

### 5.3. Operating Self-Verifying Monitoring

Safe monitoring must answer **"are dangerous events occurring?"** and **"is detection still working?"**

Example verification checks:

- Trigger an authorized failed-login test event in a test environment and confirm it arrives intact at the analytics store.
- Safely simulate a privileged role change event to confirm rule matching, routing, and escalation.
- Check log agents, ingestion latency, retention, log partitioning, and log read permissions.
- Audit unacknowledged alerts, disabled rules, alert noise, and on-call handoffs.

Protect logs against unauthorized editing or deletion while honoring retention schedules, data classification, and applicable privacy obligations.

### 5.4. Risk-Based Vulnerability Detection and Remediation

Operational safety cannot be judged by raw CVE counts alone. Remediation decisions must weigh exploitability, asset exposure, processed data, real-world threat activity, patching disruption risk, and existing mitigations.

Typical workflow:

~~~text
Asset / version inventory
  -> Receive vulnerability advisories and verify applicability
  -> Assess impact, priority, and owner
  -> Controlled patching / mitigation / isolation
  -> Post-change verification and re-scan
  -> Record evidence; close or track exception
~~~

When immediate patching is impossible, document compensating controls, approver, expiration, and reassessment schedule. Internal risk acceptance does not automatically remove legal or contractual obligations.

## 6. Safe Behavior Under Faults and Service Degradation

A critical dimension is **how the system behaves when a security component fails**.

- **Fail closed in access control:** if permissions cannot be verified, deny sensitive actions by default. This suits admin APIs, though it can impact availability.
- **Bounded graceful degradation:** if a course recommendation service fails, disable only that feature; never let failures bypass authentication or authorization.
- **Blast-radius isolation:** a failure in one tenant, service, or account must never expose another tenant's data.
- **Integrity during recovery:** do not merely "restart"; verify code, configs, keys, and data were not tampered with.
- **Controlled emergency access:** when primary admin paths fail, emergency access needs clear triggers, tracking, revocation, and post-use audits.

**No single fail-open or fail-closed rule fits every system.** In systems directly affecting human life or physical machinery, blocking an action can introduce new physical hazards. Coordinate security risk assessment with functional safety engineering and domain mandates.

## 7. End-to-End Scenario: Config Change Exposes Admin API

**Context.** An online learning platform runs its backend and admin console in the cloud. An engineer modifies network settings to fix connectivity with a reporting system. The change unintentionally exposes the admin API to the Internet; the API still requires login, yet one legacy endpoint performs incomplete authorization checks.

**Operational safety objectives:**

- OPS-01: Every change to the production network surface must be reviewed and verified pre- and post-deploy.
- OPS-02: The admin API is reachable only via authorized network paths and identities.
- OPS-03: Critical drift events must be detected and handled per runbook.
- OPS-04: Post-incident, confirm the erroneous path is closed and potential data impact is assessed.

### 7.1. Risk Analysis and Control Mapping

| Risk / Failure Path | Preventive Control | Detection and Response | Assurance Evidence |
|---|---|---|---|
| Rule accidentally widens access | IaC, peer review, policy-as-code checking ingress | Alerts on security group changes, exposure scans | Pull request, policy check outputs, live configuration |
| Endpoint misses authorization | Authorization tests, gateway policy, code review | API logs, unauthorized access alerts, endpoint lock | Test reports, route configs, access logs |
| Attacker exploits before fix | Minimize public surface, least privilege | Incident triage, isolation, access and data review | Incident timeline, log queries, analysis findings |
| Fix rule without fixing root cause | Root cause fix, IaC as single source of truth | Retest, drift detection, preventive actions | Remediation diffs, post-deploy checks, finding ticket |

### 7.2. Four Different Outcome Scenarios

**Scenario A — Blocked before deployment.** Pipeline detects the public ingress rule and fails. Evidence exists for the preventive check; still verify pipeline policies cannot be bypassed and all in-scope systems route through it.

**Scenario B — Deployed then detected early.** Monitoring detects drift, on-call confirms and rolls back. Detection/response capability can be evaluated, yet record that prevention failed to block the error.

**Scenario C — System runs normally with no alerts.** Availability may meet SLO while operational safety fails; never conclude the system is safe merely because users can access it.

**Scenario D — Port closed without impact verification.** Never mark the finding complete while unauthorized access doubts, log gaps, or missing authorization retests remain. Containment reduces impact; it is not the full assurance conclusion.

### 7.3. Recording an Evidence-Backed Claim

An illustrative record might look like:

~~~yaml
claim_id: OPS-NET-01
claim: "Production admin API access paths are restricted and verified on change"
scope:
  environment: production
  assets: ["admin-api", "api-gateway", "network-policy"]
criteria:
  - "No admin access path exists outside approved scope"
  - "All network-policy changes have mandatory verification results"
controls:
  - "IaC review and policy-as-code"
  - "Runtime exposure monitoring"
  - "Authorization regression testing"
evidence:
  - "Timestamped commit/PR and pipeline results"
  - "Live gateway and network configuration exports"
  - "Access test results from unauthorized sources"
  - "Alerts and incident tickets on deviations"
owner: "Platform Security"
limitations:
  - "Inspection scope excludes the third-party reporting system"
status: "Determined only after reviewing sufficient evidence"
~~~

Control names and criteria in the example follow internal conventions. Real assessments must add timestamps, system versions, exact access path sets, and approved exceptions.

## 8. From Controls to Assurance Conclusions

For trustworthy assurance, do not stop at asking **"does the control exist?"** Examine three layers:

| Layer | Question | Example Evidence |
|---|---|---|
| **Design effectiveness** | Does the designed control address the right risks and key failure paths? | Threat models, policy criteria, architecture diagrams, reviews |
| **Implementation effectiveness** | Is the control actually applied to the target production system/state? | Exported configurations, asset inventories, live inspection results |
| **Operating effectiveness** | Does the control operate consistently across the period and during events? | Pipeline history, change samples, logs, alerts, incidents, retest results |

### 8.1. Claim–Argument–Evidence (CAE) Model

- **Claim — what we assert:** "Sensitive production changes are controlled."
- **Argument — why it holds:** The process scopes changes, enforces pre-deploy policies, requires risk-based approvals, and monitors post-deploy state; if one layer misses an error, detection/response layers catch it.
- **Evidence — verification data:** versioned policies, production change population for the period, pipeline runs, approval records, deploy logs, drift alerts, and exception handling records.

A sound claim specifies **scope, period, criteria, assumptions, evidence, and limitations**. Never claim "all changes are safe" based on a single passing pipeline run.

### 8.2. Evidence Quality

Evaluate at least these criteria:

1. **Relevance:** does evidence relate directly to the risk and claim?
2. **Sufficient scope:** does it cover all relevant environments, assets, and deployment flows?
3. **Timeliness:** does it span the operational period rather than a single configuration snapshot?
4. **Source trustworthiness:** can provenance, timestamps, versions, and edit controls be verified?
5. **Representativeness:** full population or sample; are sampling criteria and limits disclosed?
6. **Reproducibility:** can an assessor reconcile against source systems or repeat checks under suitable conditions?

A screenshot showing an alert dashboard as "healthy" reflects only a point-in-time display. It does not prove rules fire on real events or responders act on time. Operational claims need evidence of **real events or controlled tests during the assessment window**.

### 8.3. Assessment Statuses

An internal governance status set might include:

| Status | Meaning | Action |
|---|---|---|
| **Pass** | Control meets criteria within defined scope and period with sufficient evidence | Maintain monitoring and reassessment schedule |
| **Fail** | Verifiable deviation from criteria exists | Open finding, assess impact, remediate, and retest |
| **Insufficient evidence** | Cannot conclude due to gaps in scope, data, or testing | Gather missing evidence or narrow the permitted claim |
| **Not applicable** | Requirement does not apply in scope with documented rationale | Record decision and re-evaluate upon change |

Official audit reporting classifications must follow the rules of the applicable audit program or standard.

## 9. Testing Operational Safety

No single test confirms the entire objective. Select tests by risk type and impact.

### 9.1. Pre-Deployment Testing

- Validate IaC configurations and authorization/network rules.
- Test security functions on sensitive access paths.
- Scan dependencies, images, and embedded secrets.
- Test rollbacks or the ability to disable changes safely.
- Verify pipelines deploy only approved artifacts.

The goal is catching common faults and harmful states **before real users are exposed**.

### 9.2. Operational Testing

- Reconcile approved baselines against live production state (drift).
- Audit live accounts/permissions and run controlled unauthorized-access checks.
- Verify a simulated alert traverses the full detection → ticket → escalation chain.
- Run scenario-based backup restores, recording data completeness and recovery duration.
- Test secret/token revocation after suspected exposure.
- Review emergency changes and open exception aging.

Penetration tests or service-degrading drills require explicit scope, scheduling, approval, and abort criteria. For critical production systems, prefer equivalent environments or blast-radius-limited tests where suitable.

### 9.3. Incident Drills (Tabletop / Incident Drill)

A tabletop drill for "compromised CI/CD token" should clarify:

1. Who receives the alert and validates the incident?
2. Who holds authority to pause pipelines, revoke tokens, and isolate runners?
3. How do we identify potentially tampered artifacts or configurations?
4. Do we need to restore trusted artifacts or rotate related secrets?
5. Which evidence must be preserved, and who handles notifications under current obligations?
6. What criteria allow reopening pipelines, and who signs off?
7. Post-drill, which findings need owners, deadlines, and retests?

**Drill outcomes** evidence process readiness within the tested scenario; they do not automatically prove capability across every possible incident type.

## 10. Setting Metrics and Acceptance Thresholds

Metrics track progress toward objectives; distinguish **activity metrics** from **security outcome metrics**.

| Metric | Meaning When Tracked | Limitations |
|---|---|---|
| Percentage of production changes with required checks completed | Pre-deploy control coverage | Passing pipelines do not prove policies are accurate or un-bypassed |
| Percentage of critical drift resolved within SLA | Misconfiguration detection and fix capability | Depends on complete asset visibility |
| Time from detection to confirmation and containment | Response capability | Must also weigh difficulty, impact, and detection start timestamps |
| Percentage of privileged rights still valid (sampled/full) | Access governance | Non-representative sampling can hide stale accounts |
| Percentage of restore tests meeting RPO/RTO | Confidence in recoverability | Must verify data integrity and right data scope, not just speed |
| Overdue vulnerabilities by risk tier | Security remediation debt | Severity scores alone do not represent full exploitability |
| Age and count of open control exceptions | Residual risk backlog | Few exceptions may signal incomplete tracking processes |

**RTO (Recovery Time Objective)** is the target maximum time to restore a function/service after disruption. **RPO (Recovery Point Objective)** is the maximum acceptable data loss measured by recoverable point-in-time. Both are set by business impact and risk, and must be verified with realistic tests.

A metric rising or falling alone never proves the program is safer. Fewer alerts could mean fewer attacks—or disabled rules. Always read metrics alongside **coverage, data quality, and detection health checks**.

## 11. Connecting to Audits and Compliance

Continuous security assurance and compliance assessments connect directly:

- **Requirements / criteria:** derived from laws, contracts, policies, or applicable frameworks (such as access control, change management, or response plans).
- **Control owner:** ensures controls are designed, implemented, and operated properly.
- **Evidence owner:** ensures source data is collected, protected, and provided within the period.
- **Assessor / auditor:** checks methodology, evidence reliability, pass conditions, and exceptions.
- **Risk owner:** decides residual risk treatment within delegated authority.

Satisfying a compliance checklist supports assurance yet **does not replace empirical verification**. Conversely, a system with strong operational controls may still fall short of a specific contractual or legal clause.

Never claim "system certified operationally safe" solely from internal tests or audits. Each framework/program has **its own scope, criteria, and attestation rules**; claims must stick strictly to applied evidence and criteria.

## 12. Handling Findings and Sustaining Continuous Assurance

When a control fails, establish a clear accountability loop:

~~~mermaid
flowchart LR
    A["Evidence-backed finding"] --> B["Assess impact and prioritize"]
    B --> C["Owner, plan, and due date"]
    C --> D["Remediate or add compensating control"]
    D --> E["Retest and collect fresh evidence"]
    E --> F{"Meets criteria?"}
    F -->|No| C
    F -->|Yes| G["Update claim, close finding"]
    G --> H["Monitor for recurrence"]
~~~

Finding records should include: requirement and control IDs, discovery conditions, evidence, affected assets, root cause, risk level, owner, due date, risk acceptance decisions if any, retest outcomes, and closure approver.

**Example:** Inspection shows a service account retained admin rights after its application was decommissioned. Do not close the finding merely because a ticket says "revoked." Verify actual privileges are gone, related credentials are disabled if needed, no alternate path exists, and offboarding processes are updated to prevent recurrence.

### 12.1. Reassessment Triggers

Operational safety must be reassessed when:

- Adding environments, services, tenants, or sensitive data categories.
- Changing identity providers, CI/CD tools, deployment flows, network policies, or logging systems.
- New vulnerabilities affect existing controls.
- Critical vendors change responsibilities, architecture, or contracts.
- Incidents, near misses, failed drills, or audit findings occur.
- Risk appetite, internal criteria, or compliance obligations change.

"Continuous assessment" does not mean running every check every second. Choose **risk-based cadences** combining event-driven checks on change with periodic verification.

## 13. Easy-to-Make Mistakes

**"High uptime means safe operations."** Uptime reflects part of availability. A stable system can still have overly broad permissions, missing logs, and no incident investigation trail.

**"Having a change process is enough."** Prove changes actually traverse the process, emergencies are governed, no unmanaged bypass exists, and controls keep working post-deploy.

**"Having backups guarantees recovery."** Verify data completeness, tamper/delete protection, availability of restore keys/metadata, and passing restore drills.

**"No alerts means no problems."** Detection may be broken or lack coverage. Verify telemetry, rules, routing, and responder readiness.

**"Rollback is always safe."** Rollback can break schema compatibility, reintroduce patched flaws, or lose valid changes. Define safe rollback conditions upfront.

**"Closing the ticket handles the risk."** Close only with remediation and retest evidence, or with authorized risk treatment matching applicable obligations.

## 14. Practical Exercise

**Scenario:** An online learning platform uses a cloud database, CI/CD, and an external email provider. Within one week, three issues arise: (a) a schema-modifying release lacks a recovery plan; (b) two admin accounts of departed staff remain active; (c) backup jobs report success, yet a restore test fails due to missing decryption key permissions.

Build a table for each incident with these columns:

| Field | Guidance |
|---|---|
| Assets / risks | Learner data, admin privileges, availability and integrity |
| Security objective | Write one sentence naming subject, condition, and pass criteria |
| Controls | Select preventive and detective controls, adding response/recovery as needed |
| Test / check | State how to verify in practice without out-of-scope impact |
| Evidence | Specify data source, timestamp, state, and owner |
| Conclusion | Pass / Fail / Insufficient evidence; conclusion limits |
| Next actions | Owner, priority, deadline, retest, reassessment trigger |

**Reference Solution Guide:**

- **Schema release:** the controlled production change objective was violated if policy requires recovery plans pre-release. Assess migration compatibility, back up data as needed, design rollback/forward-fix steps, and verify with evidence before the next change.
- **Stale admin accounts:** immediately isolate/revoke per incident or offboarding procedures, reconcile HR/account lists, check access history, and fix revocation workflows. Evidence includes IAM state, HR/offboarding events, and review results.
- **Unrestorable backup:** cannot conclude recovery objectives are met. Fix decryption key permissions, protect keys, re-run restore tests in a controlled environment, and verify restored data accuracy and completeness. Job status "success" does not prove recoverability.

**Advanced question:** If locking all admin privileges during an incident would block service recovery, how would you design emergency access and monitoring evidence to balance operational safety, availability, and accountability?

## 15. Key Takeaways

- **Operational safety** is the security objective governing how systems are actually changed, used, monitored, defended, and recovered; it goes far beyond an uptime metric.
- Objectives must translate into **verifiable criteria** with owners, scope, timeframe, and risk tolerance.
- Controls should span **prevention → detection → response → recovery → improvement**; layers compensate when one fails.
- Trustworthy assurance requires evidence of **design, implementation, and operating effectiveness**, alongside explicit assessment limitations.
- Changes, incidents, and findings trigger **reassessment**, remediation, retesting, and updated conclusions; assurance must live alongside development and operations.
