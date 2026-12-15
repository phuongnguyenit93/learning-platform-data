# Operator

## Learning Objectives

After this lesson, you will be able to:

- Explain who the **Operator** is in a **security assurance** roles-and-responsibilities model, distinguishing operational duties from design, risk ownership, and independent assessment duties.
- Identify which **security controls** the Operator must deploy, monitor, maintain, and substantiate with evidence in live environments.
- Trace a secure operational loop from **baseline → controlled change → monitoring → detection → response/remediation → verification → evidence updates**.
- Build responsibility assignments, escalation workflows, and evidence packages supporting testing, audits, and risk decisions.
- Analyze a Java/Spring Boot service scenario, recognizing when the Operator may act autonomously per runbook versus when to escalate to authorized leadership.

## 1. What Role Is the Operator?

In **system operations**, the *Operator* is the person or team **executing and maintaining day-to-day operations of deployed systems**: configuring environments, monitoring health, rolling out approved changes, responding to alerts, and ensuring protective mechanisms operate as designed. Operators may belong to infrastructure operations, platform engineering, DevOps, SRE, cloud operations, or service administration teams depending on organizational setup.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is building **evidence-based** confidence that systems meet security objectives. Therefore, the Operator does not merely “keep the lights on,” but also:

1. **Enforces** security controls in environments under their care.
2. **Detects and logs** when controls drift, are disabled, expire, or fall below thresholds.
3. **Supplies operational evidence** tied to version, environment, timestamp, and actor.
4. **Escalates** issues exceeding their authority or carrying significant risk.
5. **Remediates and supports verification** following changes, incidents, or audit findings.

Example: a Java development team configured mandatory HTTPS and role-based authorization. At deployment time, an ingress could accidentally expose HTTP or open a path bypassing intended authentication. The Operator must detect baseline drift, remediate via change process, and retain evidence showing the **live running environment** complies with requirements.

**Point to remember:** The Operator is accountable for **assigned system portions and controls**, not automatically the decider of security requirements, acceptor of all residual risk, or independent certifier that the entire system is secure.

### 1.1. “Operator” Is Not Just One Title

| Real-World Title | Common Focus | Relation to Security Assurance |
| --- | --- | --- |
| **Infrastructure / Cloud Operator** | Servers, networks, cloud resources, infra access, backups. | Supplies evidence for hardening, configs, IAM, changes, and recovery. |
| **Platform / Kubernetes Operator** | Clusters, namespaces, workloads, deployment policies, monitoring. | Substantiates deployment constraints, images, runtime configs, and drift detection. |
| **Application Operator** | App operations, env configs, releases, error monitoring. | Substantiates endpoints, secrets, logging, and security configs active in release environments. |
| **SRE / On-call Operator** | Availability, resilience, alert response, SLO operations. | Supplies monitoring, response, drill, and availability evidence. |
| **SOC Analyst / Security Operator** | Monitoring security signals, triage, investigation, response coordination. | Supplies detection, investigation, handling, and escalation evidence for security events. |

These roles may be **one person in a small team** or **multiple distinct groups**. Splits must be documented in procedures and actual access tables; job titles alone do not prove who is accountable.

## 2. Where Does the Operator Sit in the Security Assurance Chain?

Security assurance starts from **risks and security objectives**, translates into **requirements and security controls**, then gathers evidence from testing, reviews, operations, and audits. The Operator plays a crucial role at the **operating controls** and **live environment evidence** stages.

```mermaid
flowchart TD
    A["Risk owner: sets risk levels, decides within authority"]
    B["Security / architect: requirements, controls, verification criteria"]
    C["Engineering: implements application and automation"]
    D["Operator: configures, operates, monitors controls"]
    E["Security assurance: evaluates evidence and gaps"]
    F["Audit / independent reviewer: assesses within assigned scope"]
    G["Findings / residual risk / remediation decisions"]
    A --> B --> C --> D
    D -->|"Status, logs, check results"| E
    E --> F
    F --> G
    G -->|"Approved actions and changes"| D
    G --> A
```

| Role | Typical Decisions / Responsibilities | What Not to Infer |
| --- | --- | --- |
| **Service owner** | Accountable for operational outcomes and service requirements; prioritizes fix resources. | Always directly executes every technical step. |
| **Security architect / control owner** | Designs or owns control requirements and matching assessment criteria. | Automatically knows production config is right without live evidence. |
| **Developer / engineering** | Builds apps, patches code, and tests owned security properties. | Passing CI tests automatically equals right production config. |
| **Operator** | Maintains baselines, executes changes, monitors, handles ops tasks, stores evidence. | Holds authority to self-accept out-of-bounds risk or bypass controls. |
| **SOC / incident response** | Analyzes alerts, investigates, and coordinates incidents per playbooks. | Every alert is a confirmed security incident. |
| **Assurance reviewer / internal audit** | Evaluates evidence quality, control effectiveness, and deviations. | Needs only to trust verbal “configured properly” claims from operations. |
| **Risk owner** | Decides residual risk treatment within authority and policy. | Can waive mandatory obligations or bypass verification via a single email. |

Separating **the changer** from **the approver or verifier** must scale with asset sensitivity. In small environments lacking staff for strict separation, organizations should apply compensating reviews, tamper-resistant logs, and suitable independent oversight.

## 3. Core Responsibility Groups of the Operator

### 3.1. Maintaining Approved Configuration Baselines (Secure Baseline)

A baseline is the **approved** configuration state for environments, applications, and infrastructure: software versions, security features, permissions, network configs, logs, data, and recovery requirements. The Operator must know the **authoritative source**, **scope**, and **configuration drift detection methods**.

Examples:

- Administrative endpoints are not publicly exposed beyond permitted scope.
- Workloads run with appropriate least privilege, never auto-granting admin rights to application service accounts.
- Sensitive configuration values are pulled from organizationally approved secret stores.
- Ingress, TLS, and network access policies match approved data-flow diagrams.
- Security logs and audit data ship to centralized storage with access controls, synced clocks, and policy-compliant retention.

The Operator must distinguish **a command succeeded** from **final state matches baseline**. An IaC tool reporting `apply success` is insufficient if resources were edited out-of-band or live runtime config differs.

### 3.2. Operating Access Rights and Secrets

Routine activities include granting/revoking operational access per approved requests, checking privileged accounts, managing secret lifecycles, and coordinating key rotation upon suspected exposure.

Applied principles:

- **Least privilege:** grant only rights needed for the role, asset, and timeframe.
- **Separation of duties:** prevent one person from self-approving sensitive changes they proposed when controls demand independent checks.
- **Time-bound access:** emergency or temporary privileges must carry expiration, reason, and audit trails.
- **Joiner–mover–leaver:** permissions adjust when staff join, switch roles, or leave.
- **Secret handling:** never paste passwords, tokens, or private keys into tickets, logs, command history, or broadly readable audit reports.

**Evidence:** access request and approval tickets, IAM policy snapshots, grant/revoke history, periodic access review outcomes, rotation or revocation logs. Never attach **actual secret values** to prove rotation occurred.

### 3.3. Managing Patches, Dependencies, and Protective Configs

When CVEs or config alerts arise, the Operator must identify **which live services actually use the component**, impact scope, and accountable contacts. For Java libraries, developers typically patch dependencies and run compatibility tests; the Operator coordinates release scheduling, deployment, observation, and verifying patches are running.

Do not conclude remediation solely because a library was updated in a code branch. Evidence may require:

- Built image or artifact version, signed/verified per internal standards (if any).
- Change approval records and CI/security test results.
- **Actual** deployed versions across every environment, including instances still running old versions.
- Rescan/retest results and residual risk posture.

### 3.4. Monitoring, Alerting, and Initial Triage

The Operator is responsible for **receiving the right signals** and responding per playbook. Common alerts: abnormal spike in auth failures, out-of-band IAM changes, stopped security logs, widened firewall rules, availability drops after policy edits, or expiring certificates.

A meaningful alert must specify:

1. Affected asset/environment and trigger condition.
2. Priority or severity triage criteria.
3. Assigned responding person/team and backup.
4. Runbook or escalation path if needed.
5. Data fields and evidence storage location for verification.

Do not automatically treat every anomaly as a confirmed breach. The Operator records initial assessment, **observed facts**, **hypotheses under test**, and current data limitations.

### 3.5. Backup, Recovery, and Availability

For **availability** and **integrity**, the Operator maintains backups, restricts access to backup copies, monitors job creation, and executes **recovery drills** aligned with business goals. A log line saying “backup job completed” does not prove backups can restore, data is complete, or RPO/RTO targets are met.

**Evidence:** approved backup configs, run times and statuses, restore test results in suitable environments, measured RPO/RTO, failures, and corrective actions. When testing restores, use test data or protect personal data per policy.

### 3.6. Managing Logs and Audit Data

The Operator operates the event collection pipeline: log coverage, clock sync, read permissions, retention periods, tamper protection as required, and queryability by request ID. Avoid logging unnecessary sensitive data like credentials, authorization headers, or request bodies carrying personal data.

For example, to prove `SEC-LOG-01: admin permission changes are logged`, verify **events actually generate, reach the log store, are queryable, and restrict read access**, rather than submitting a screenshot of a “logging enabled” checkbox.

## 4. Operator Tasks Across Different Timeframes

| Timeframe | Primary Activities | Evidence Outputs |
| --- | --- | --- |
| **Pre-deployment** | Compare changes against baseline, verify approvals, prepare rollback, assess permission/log impact. | Change record, artifact version, pre-deploy check results, rollback plan. |
| **During deployment** | Execute change within scope, watch safety and availability signals, record timestamps. | Deployment record, system events, permitted execution logs. |
| **Immediately post-deploy** | Verify versions, secure connectivity, key endpoints/permissions, and telemetry. | Post-deploy verification results, timestamped configuration snapshots. |
| **Ongoing operations** | Monitor alerts, reconcile drift, inspect secrets, IAM, backups, certificates, vulnerabilities. | Health/security check reports, drift findings, audit trails. |
| **Upon findings** | Triage, preserve evidence, apply runbook, escalate, support fixes and verification. | Tickets, incident timelines, evidence links, retests, risk decisions. |
| **Periodic** | Access reviews, recovery drills, exception and security debt reviews, trend reporting. | Review outcomes, drill records, assurance reports, decision minutes. |

This timeline distinguishes **preconditions before putting a control into production** from **proving the control stays effective after many changes**.

## 5. Clear Delegation with RACI and Decision Authority

RACI represents four responsibility groups: **R (Responsible)** – executes; **A (Accountable)** – bears ultimate accountability for outcomes; **C (Consulted)** – consulted; **I (Informed)** – informed. The matrix below is an **example** with combined roles for learning, not a mandatory structure.

| Activity | Operator | Service Owner | Security Team | Assurance Reviewer | Risk Owner |
| --- | --- | --- | --- | --- | --- |
| Check runtime config drift and log findings | **R** | **A** | C | I | I when exceeding threshold |
| Execute approved infrastructure changes | **R** | **A** | C when security-impacting | I | I when high-risk |
| Define security requirements and thresholds for ops controls | C | C | **A/R** | C | I |
| Initial triage of infrastructure alerts | **R** | **A** | C or R per playbook | I | I as needed |
| Prepare operational evidence for audits | **R** | **A** | C | C (defines verification criteria) | I |
| Independently assess effectiveness of assigned controls | C (supplies evidence) | C | C | **A/R** | I |
| Accept residual risk within authority | C | C | C | I | **A/R** |

Any concrete task needs **one clearly designated Accountable owner** and a backup where needed. When an organization divides duties by asset, apply the matrix **per control**, not just per department. For instance, modifying a network policy and accepting business risk for a firewall exception belong to different authorities.

### 5.1. What Can the Operator Decide?

**May act autonomously per approved runbook:** validate alerts, restore a component via standard procedures, isolate workloads per predefined playbooks, collect permitted telemetry, roll back under pre-approved trigger conditions.

**Requires approval/escalation per policy:** out-of-baseline changes, disabling logging, temporarily bypassing authentication, out-of-process admin grants, altering retention, external notifications, accepting risk above thresholds. Emergency exceptions (break-glass) require trigger rules, audit trails, and post-facto review.

**Never infer:** having production access automatically grants authority to approve changes or declare a product “meets all security requirements.”

## 6. The Operator and Security Assurance Evidence

An assurance program must answer: **What requirement? Which control? Who operates it? How do we know it actually works? Which version/environment was checked?** The Operator generates or supplies most runtime evidence.

### 6.1. Linking Risks, Requirements, Controls, and Evidence

Consider a Java/Spring Boot service providing a learning progress API:

| Component | Illustrative Content |
| --- | --- |
| Risk | Attackers or unauthorized users access admin features and learner data via misconfigured runtime settings. |
| Requirement `SEC-OPS-01` | Only approved administrative endpoints may be accessed via permitted channels and principal groups. |
| Control design | Ingress policy, app authentication/authorization, and Actuator exposure scope. |
| Developer part | Define endpoints, apply Spring Security, write application tests. |
| Operator part | Deploy right config, verify runtime ingress/exposure, monitor drift, capture evidence. |
| Claim | “In version and environment X, admin endpoints are not exposed outside approved scope.” |
| Evidence | Live routing observation results, deployed config, allow/deny tests, monitoring logs, and build/commit. |
| Reassessment trigger | Ingress changes, network path changes, Spring Boot/Security upgrades, or adding Actuator endpoints. |

An **illustrative** app configuration restricting HTTP-exposed Actuator endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: "never"
```

This is **one application-layer control**; it does not prove ingress, network policies, access controls, or other admin APIs are secure. The Operator must verify **live running** configs, while security designers decide which endpoints may appear in each environment.

### 6.2. Claim – Argument – Evidence for the Operator

**Claim:** “On build `release-X` in production, only approved Actuator endpoints are exposed; access from outside the admin zone cannot read sensitive management data.”

**Argument:**

1. Configuration is controlled through pipelines and approved config sources.
2. Network/ingress policies allow only scoped routes and traffic origins.
3. Post-deploy checks verify permitted endpoints work, disallowed endpoints are denied, and runtime matches baseline.
4. Change monitoring and periodic drift checks detect post-release deviations.

**Evidence:** build ID, approved config diffs, runtime state, test request outputs from relevant network zones, tickets/approvals, deploy logs, drift scan results, and reviewer evaluation records.

**Limitations:** one staging test cannot substantiate production or future releases. Results must also distinguish `401/403` from protection policies versus `404` from unexposed endpoints; status codes alone hold meaning only with known request paths, configs, and test scope.

### 6.3. What Should an Evidence Record Contain?

```yaml
control_id: SEC-OPS-01
claim: "Runtime exposes only approved administrative endpoints"
system: "learning-platform"
environment: "production"
release: "release-X"
observed_at: "<timestamp>"
operator_role: "platform-operator"
approval_ref: "change/<approved-id>"
baseline_ref: "baseline/<revision>"
checks:
  - test: "approved endpoint accessible from allowed route"
    result: "PASS" # Use only when backed by real test output
    evidence_ref: "secure-artifacts/<test-run>/allowed-route"
  - test: "restricted endpoint denied from external route"
    result: "PASS"
    evidence_ref: "secure-artifacts/<test-run>/restricted-route"
drift_check_ref: "secure-artifacts/<drift-run>"
open_findings: []
reassess_when:
  - "Ingress, Spring Boot, or security config changes"
```

All IDs, timestamps, and results above are **placeholders illustrating structure**. In real systems, evidence must point to existing artifacts accessible under authorization controls. When collecting, avoid attaching raw secrets or user data. **Self-reported “all good” statements never replace reproducible verification results.**

## 7. Verifiable Operational Runbooks

A **Runbook** is an approved procedure enabling the Operator to execute a task safely and consistently. A strong security assurance runbook should include:

1. **Purpose and linked control:** e.g., `SEC-OPS-01` – restricting administrative endpoints.
2. **Scope and trigger conditions:** environment, service, trigger from alerts or changes.
3. **Prerequisites:** least-privilege access, ticket/approval, on-call person, authorized tooling.
4. **Pre-change observation steps:** inspect state and gather needed facts.
5. **Permitted change steps:** execution, rollback, checkpoints, and when to stop/escalate.
6. **Acceptance criteria:** post-change checks that must pass and be recorded.
7. **Error handling:** response owner, keeping the system safe, escalation path.
8. **Evidence:** where reports live, deploy IDs, timestamps, operator, and review results.

### 7.1. Example: Detecting Unexpected Actuator Exposure

**Scenario:** after upgrading `progress-api`, the Operator sees ingress allowing access to an administrative endpoint absent from the approved list. The Operator must diagnose root cause and restore protective boundaries. This teaches the **inspection workflow**, not instructions to run blindly on any live production environment.

**Illustrative runbook:**

1. Open a ticket noting timestamp, service, environment, trigger, and observed impact. If exploitation or data exposure is suspected, trigger incident response immediately.
2. Reconcile baseline/approvals against active routes and Actuator configs in the deployed build. Check both runtime app config and reverse proxy/ingress layers.
3. Identify drift: which endpoint is reachable, from which zones, whether auth is enforced, and whether sensitive data is exposed. Check strictly within authorized scope without downloading unnecessary data.
4. Using runbook-approved actions, restrict risky access paths or roll back to an approved release; out-of-scope edits require approval or escalation.
5. Rerun checks from permitted and prohibited access zones; record results, build, environment, config revision, and timestamps.
6. Review root cause: Git configs, Helm values, deploy flags, policy drift, or manual edits. Add guardrails/tests to prevent recurrence.
7. Hand evidence to an authorized verifier, update the finding, and close only once criteria are satisfied.

**Special note:** if an external check receives `403`, verify the test request actually traversed the expected network path and auth/authz is enforcing. A request failing due to DNS or timeout **does not prove** access was properly blocked.

### 7.2. Read-Only Status Checks Before Making Changes

On Kubernetes platforms, the Operator can run **read-only status** commands within internal permissions, such as:

```bash
# Illustrative example: inspect workload metadata and rollout status only.
kubectl -n learning-prod get deployment progress-api
kubectl -n learning-prod rollout status deployment/progress-api --timeout=30s
kubectl -n learning-prod get ingress
```

These commands do not prove security objectives are met; they provide only partial **observational context**. Assessing access protection additionally requires ingress rules, policies, identities, test request outputs, and matching baselines. Avoid accidentally dumping configs containing secrets or personal data into CI logs or tickets.

## 8. Responding to Findings, Incidents, and Residual Risk

Operators are often among the first to see alerts, yet must distinguish:

- **Event:** signal or occurrence needing evaluation, not necessarily security-impacting.
- **Finding / vulnerability:** control deviation or weakness posing risk, found via reviews, tests, scans, or audits.
- **Incident:** event evaluated as an incident per organizational criteria; may require response coordination, evidence preservation, and notification duties.
- **Residual risk / exception:** remaining risk or temporary control non-conformance handled via an authorized decision with defined expiration and conditions.

```mermaid
flowchart TD
    A["Operator receives alert or finding"]
    B["Record asset, time, scope, and minimum evidence"]
    C{"Signs of active incident?"}
    D["Trigger response and escalate per playbook"]
    E["Triage finding, determine owner/severity"]
    F["Apply permitted action / fix via change"]
    G["Re-verify on live version"]
    H{"Sufficient passing evidence?"}
    I["Reviewer verifies, updates claim, and closes finding"]
    J["Reopen or escalate to risk owner for decision"]
    A --> B --> C
    C -->|Yes or reasonable suspicion| D
    C -->|Not confirmed incident| E
    D --> F
    E --> F
    F --> G --> H
    H -->|Yes| I
    H -->|No| J --> F
```

### 8.1. Escalation Rules Require Explicit Conditions

Triggers should be predefined. Examples:

- Concrete signs of unauthorized access, sensitive data exposure, or severe outage.
- Suspected production secret leak; requires coordinated revocation/rotation per runbook, evidence protection, and scope checks.
- Critical security control disabled, audit logs lost, or authentication failing.
- Operator lacks authority to act, lacks approvers, or intended steps might destroy evidence.
- Owner unresponsive, overdue alerts, or risks exceeding operational thresholds.
- Potential notification obligations to customers, partners, or regulators.

Acknowledge, remediation, and update timelines must align with **risk severity and real on-call schedules**. For example, an organization might require Critical alerts to be acknowledged within 15 minutes—that is strictly an **internal example**, not a universal standard or legal deadline for every case.

**The Operator may execute emergency actions pre-approved in playbooks**, yet must never assume authority to hide incidents, delete evidence, bypass legal teams, or accept out-of-bounds risk.

## 9. Segregation of Duties and Independent Verification

Suppose an Operator holds permission to edit network rules and self-mark “passing” on a dashboard. Without an audit trail or checks from another trusted source, assurance rests solely on the modifier's self-attestation.

Depending on risk level, apply:

| Control Measure | Objective | Evidence |
| --- | --- | --- |
| **Pre-change review / approval** | Prevent unauthorized risky changes. | Change request, scope, approver, rationale. |
| **Policy-as-code / pipeline gates** | Block non-baseline configs from releasing. | Policy check results on commit/build, rule configs. |
| **Independent audit logs** | Trace who changed what, when, and via which tool. | Access-controlled centralized logs, reference records. |
| **Post-deploy verification** | Confirm live runtime state matches requirements. | Tests from proper network conditions/paths, build/environment. |
| **Independent review** | Reduce risk of self-certification or missed scope. | Reviewer conclusions, questions, and evaluated evidence. |
| **Periodic access / config reviews** | Catch privilege or configuration drift over time. | Review results, exceptions, remediation tickets. |

When one person performs multiple duties due to small team size, apply **compensating controls**: scheduled peer reviews, alerts on privileged edits, integrity-protected audit trails, or automated reconciliation from systems not fully controlled by one person.

Who holds responsibility for **accepting residual risk** must be defined by policy. Switching a ticket status to `Accepted` is merely a recordkeeping step after valid approval; it is not a decision automatically granted to the Operator.

## 10. Managing Evidence So Testing and Audits Can Verify

Security assurance connects **requirements → controls → operational outcomes → evaluation → corrective actions**. Good evidence has:

1. **Relevance:** proves the right requirement; e.g., backup jobs do not prove API authorization works.
2. **Authenticity:** trustworthy collection source, timestamped, tied to environment and version.
3. **Integrity:** protected against unauthorized edits; clear who added, changed, or approved.
4. **Coverage:** includes passes, failures, exceptions, and uncovered paths.
5. **Repeatability:** preserves enough conditions to rerun checks or re-evaluate assessments.
6. **Currency:** records reflect the system after the latest control-relevant change.
7. **Data security:** avoids creating new risks by putting tokens, user logs, or secret configs into reports.

### 10.1. Evidence to Retain for Operational Controls

| Control | Claim to Evaluate | Evidence the Operator Can Supply |
| --- | --- | --- |
| `SEC-IAM-01` | Production access is granted, reviewed, and revoked per approval. | Request/approval records, role assignment snapshots, revoke history, access reviews. |
| `SEC-CONF-01` | Runtime config complies with approved baseline. | Baseline revision, drift scan results, deployment manifests, and timestamped runtime snapshots. |
| `SEC-LOG-01` | Key security events generate and remain queryable within retention. | End-to-end log tests, collection latency, retention config, permission checks. |
| `SEC-SEC-01` | Secrets are protected and rotated on schedule or suspected leak. | Secret version metadata, rotation tickets, re-deploy/test logs using new keys; never store key values. |
| `SEC-BAK-01` | Data is recoverable per set targets. | Restore drill results, measured RPO/RTO, failures, and fix actions. |
| `SEC-PATCH-01` | Vulnerable components are addressed per risk priority. | Deployed build/version, rescans, tickets, and properly authorized exceptions. |

An operational check record can be logged as:

```text
Control: SEC-CONF-01
System/environment: progress-api / production
Baseline revision: <approved-revision>
Deployment revision: <running-revision>
Observed at: <timestamp>
Check: ingress, workload privilege, log sink, secret reference
Result: PASS | FAIL | INSUFFICIENT_EVIDENCE
Finding refs: <ticket-or-none>
Evidence refs: <protected-artifacts>
Operator: <role/account>
Reviewer: <role/account, when applicable>
Recheck trigger: config or architecture changes
```

Never use `PASS` without running actual checks. If tooling cannot reach the environment, the result should be **`INSUFFICIENT_EVIDENCE`**, recording timestamp, reason, and responsible party; that status does not imply the control is either broken or valid.

## 11. Metrics for Monitoring Security Control Operations

Metrics reveal **assurance gaps** and unstable controls:

| Metric | Governance Question | Careful Interpretation |
| --- | --- | --- |
| % of critical controls with valid runtime evidence | Have critical requirements been verified in relevant environments? | Having an “evidence file” does not guarantee sufficient quality. |
| Time from drift detection to acknowledgment | Do alerts reach accountable responders? | Fast acknowledgment does not mean remediated. |
| Time to verified remediation | How long do vulnerabilities/misconfigs persist? | Count as fixed only after passing retest. |
| Overdue findings by risk level | Which controls urgently need resources? | Never downgrade severity to polish reports. |
| % of changes with approvals and post-deploy checks | Is the change process followed? | An approved ticket does not guarantee right runtime state. |
| % of restore drills meeting RPO/RTO | Do backups restore under test conditions? | Must specify systems, data, and test limitations. |
| % of overdue privileged grants | Are temporary privileges actually revoked? | Verify on the source system, not just request lists. |
| Exceptions nearing expiration | Are risk acceptance decisions reviewed on schedule? | Few exceptions may reflect under-reporting. |

These metrics support decisions; **no single KPI proves a system is secure**. Cross-reference against asset class, risk level, operational scope, and collection tool reliability.

## 12. Applied Scenario: Configuration Drift on a Java System

**Context:** a learning platform runs `progress-api` (Java/Spring Boot) on Kubernetes. Per baseline, the app exposes only Actuator `health,info` over allowed networks. Following a release, monitoring detects an additional Actuator endpoint reachable via public ingress. A deploy checklist still shows “succeeded.” At discovery time, there is no evidence outsiders actually accessed sensitive data.

### 12.1. Responsible Operator Handling

**1. Log and preserve context.** Create a finding tied to service, environment, release, timestamp, access path, baseline, and valid observations. Limit sensitive data inside tickets; link to protected artifacts.

**2. Risk-based triage.** Verify exposure extent, affected endpoints, whether auth is required, exposed data potential, and signs of real access. If grounds exist to suspect an incident, trigger the response playbook.

**3. Escalate to proper authority.** Notify service owner, security team, and on-call incident responder when thresholds hit. If isolation or rollback sits within approved runbooks, execute per conditions; out-of-scope actions route to appropriate approvers.

**4. Fix root cause.** Inspect changes in app configs, ingress, pipelines, or operator permissions. Update via change control, ensuring all affected environments are fixed. Engage developers for code fixes if the issue lives in the app.

**5. Verify.** Run checks from public paths and permitted admin zones, reconcile outputs against criteria, verify runtime revision and drift. Store results bound to the fixed version.

**6. Verified finding closure.** Submit evidence to an authorized reviewer; mark `Verified/Closed` only when criteria hold. Any remaining exception requires a decision, interim mitigation, owner, and review date.

**7. Continuous improvement.** Add pipeline tests blocking non-allowlisted endpoint exposure, check drift post-release, verify alert channels reach right owners; update claims and evidence for `SEC-OPS-01`.

### 12.2. Self-Practice Questions

1. Which decisions can the Operator execute autonomously per runbook versus requiring approval from the service owner, security team, or risk owner?
2. Why is “pipeline deploy success” **insufficient** as evidence that administrative endpoints are protected?
3. Write a concrete **claim** regarding endpoint exposure scope and propose at least four pieces of evidence supporting it.
4. If the operator fixes Helm values yet production still has one old-version pod running, can the finding be closed? What must be checked?
5. If a test from the public network receives a `timeout`, can the security control be concluded passing? Why or why not?
6. How should a small team with only one on-call Operator in production design independent verification or compensating controls?

**Reference guidance:** The Operator is accountable for observing runtime state and coordinating fixes within granted authority. Evidence must reconcile requirements against ingress policies, Spring Boot configs, live releases across all relevant instances, tests from exact network conditions, and change logs/records. A `timeout` merely says that test path failed at that moment; it does not prove proper denial mechanisms. Never close findings while stale instances remain or verification is missing. For sensitive changes, enforce approvals, audit trails, and independent reviewers or guardrails matched to risk.

## 13. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| “Operators only need to keep uptime.” | Operating security controls, detecting drift, fixing, and supplying evidence are also assigned responsibilities. |
| “With a security design, production is guaranteed safe.” | Live configs, permissions, networks, versions, and behavior can diverge from design. |
| “Green CI means runtime controls pass.” | CI verifies within its scope; deployment environments must also be checked. |
| “Operators have production access so they can self-accept risk.” | Operational privilege and risk acceptance authority are separate responsibilities. |
| “Fix merged means the finding is closed.” | Must prove proper deployment and passing retests within required scope. |
| “Lots of logs equal strong assurance.” | Logs must substantiate right claims, be trustworthy, properly protected, and traceable. |
| “Successful backup means guaranteed recovery.” | Must test restores and measure recovery targets in specific contexts. |
| “Zero alerts means zero issues.” | Coverage may be missing, logs broken, or detection rules unsuitable. |

## Summary

The **Operator** moves security controls from design into **an observable and verifiable operational state**. Within a security assurance program, the Operator runs systems per baseline, manages changes and privileges within assigned scope, detects drift, supports incident handling, and supplies live-environment evidence. This role's value lies in closing the loop **risk → requirement → operating control → evidence → finding → remediation → re-verification**, while clearly separating operational execution from approval, risk acceptance, and independent assessment authority.
