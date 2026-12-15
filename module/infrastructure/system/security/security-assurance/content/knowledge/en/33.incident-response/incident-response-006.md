# Recovery in Incident Response: Safe, Evidence-Backed Restoration

When a security incident disrupts systems, businesses need to restore services quickly. However, **a service returning to operation does not mean the incident was handled safely**. A restarted server may still harbor malware; a backup may have been altered; exposed access keys may remain valid; restored data may be incomplete or inconsistent. Rushing resources back into production risks reinfection, evidence loss, or triggering a second incident.

**Recovery** is the phase of returning affected systems, data, and business processes to an acceptable operating state post-incident, grounded in threat eradication/mitigation, integrity verification, and authorized risk decisions. In the **Incident response** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the focus is building an **evidence-based security assurance** process: knowing precisely what is restored, which safety conditions must be met, who confirms them, where evidence is produced, and when traffic can reopen.

After this lesson, learners can distinguish recovery from other response phases; define recovery objectives by criticality and risk; select trusted recovery sources; execute phased recovery; verify security, data, and functionality; and document results, limitations, and ongoing monitoring actions.

## 1. Where Does Recovery Fit in the Incident Handling Lifecycle?

A common workflow:

~~~mermaid
flowchart TD
    A["Detection and analysis"] --> B["Containment"]
    B --> C["Eradication or threat reduction"]
    C --> D["Phased recovery"]
    D --> E["Verification and heightened monitoring"]
    E --> F{"Conditions to return to normal met?"}
    F -->|Yes| G["Acceptance, handoff, and improvement"]
    F -->|Not yet| H["Continue containment, investigation, or remediation"]
    H --> B
~~~

Steps can run **in parallel or iteratively**. For urgent systems, an organization might restore minimal service in an isolated environment even while investigation of the old system continues. Such cases require a risk acceptance decision, restricted connectivity, and heightened monitoring. Do not view the diagram as requiring every incident type to finish one phase completely before starting the next.

| Activity | Primary Question | Example |
|---|---|---|
| **Containment** | How to keep the incident from spreading or causing further harm? | Isolate VM, revoke sessions, disable exposed tokens, block dangerous paths. |
| **Eradication** | How to eliminate root cause and ongoing exploitability? | Remove persistence, patch root flaw, rebuild clean resources, fix permission policies. |
| **Recovery** | How to return services and data to an acceptable, safe, measurable state? | Build workloads from trusted images, restore verified data, test, then reopen traffic gradually. |
| **Business Continuity (BCP)** | How to sustain minimal business operations while primary services are unavailable? | Manual order intake procedures or limited alternate services. |
| **Disaster Recovery (DR)** | How to restore technology after a major disruption per backup scenarios? | Fail over to standby region, restore database from backup, switch DNS. |
| **Post-incident review** | Why did the incident occur, what worked, and what must improve? | Root cause analysis, update runbooks, controls, tests, and remediation backlog. |

**Failover is not automatically safe recovery.** If shared admin accounts were compromised, the standby region sharing the same access rights or data replicas may also be affected. **Restoring is not automatically clean.** If backups were taken after malware established persistence, restoring can bring that exact weakness back.

## 2. Recovery Objectives: Business, Security, and Integrity

Recovery decisions must reflect which services must run, which data must be protected, and which residual risks are acceptable. Three objective groups must be defined simultaneously:

1. **Operational capability:** critical business workflows recover to minimal or full committed service levels.
2. **Safety and trustworthiness:** incident causes are eliminated or blocked from recurring within a scope sufficient to reopen operations.
3. **Data accuracy:** restored data is consistent, of valid provenance, without loss or discrepancies exceeding approved thresholds.

### Common Metrics

| Metric | Interpretation | Essential Distinction |
|---|---|---|
| **RTO — Recovery Time Objective** | Maximum outage duration an organization targets tolerating before critical functions must recover. | It is a **target**, not measured elapsed time. Define start/end points per service. |
| **RPO — Recovery Point Objective** | Time-based data loss tolerance targeting from recovery point back to a safe data point. | It is a **target**; does not prove actual data recovered sufficiently. |
| **Actual recovery time** | Actual duration from defined trigger milestone until service meets acceptance criteria. | Record timestamps and scope; never equate host boot with business readiness. |
| **Actual data loss / restore point** | Missing or unreconciled data interval post-recovery. | Can only be concluded after checking consistency and related transactions. |
| **Minimum viable service** | Minimum business flows required before partial reopening. | Must be approved by business owner; does not replace full recovery target. |
| **Recovery confidence** | Degree of evidence supporting that platform, data, and controls are ready. | State technical criteria, tests, and limits—never assign subjectively. |

Example: an ordering app has **RTO = 4 hours** and **RPO = 15 minutes** under internal policy. If outage starts at 08:00, minimal service must meet criteria before 12:00. Choosing a 07:50 restore point yields a 10-minute rollback relative to outage onset, yet transactions after that point must still be inspected: which orders might be missing, already paid, or safely replayable? These numbers are illustrative scenarios only, not mandatory standards.

**RTO/RPO are not security gates**: meeting RTO while compromised keys remain or data goes unverified is insufficient to conclude safe recovery. Conversely, extending recovery is sometimes needed to prevent re-intrusion; that decision must be recorded alongside a business impact assessment.

## 3. Entry Conditions Before Returning Systems

Before authorizing recovery, the Incident Commander and involved teams need evidence-backed answers for:

- **How well-known is the scope?** Which accounts, servers, containers, databases, networks, credentials, devices, and third parties were or could be affected?
- **How was the threat blocked or reduced?** Are suspected infected systems isolated, sessions/tokens revoked, flaws patched, or exploit paths restricted safely enough?
- **Is the recovery environment trustworthy?** Were images, templates, IaC, artifacts, identity providers, keys, and admin channels verified before reuse?
- **Are recovery data sources trustworthy?** When were backups/snapshots created, could they be pre-compromised, are hashes or integrity checks available, and can they be decrypted?
- **Is investigative evidence properly preserved?** Were logs, snapshots, configs, timelines, and forensic/compliance data retained within authorized scope?
- **Who holds authorization authority?** Have business owner, incident lead, platform/security, and residual-risk acceptor approved per procedure?
- **Is there a failure contingency?** If recovery triggers re-intrusion signs, do we know where to stop, who decides, how to return to isolation, and how to communicate?

Not every question can be fully answered during an active incident. **Undetermined items must be recorded as assumptions, limitations, or residual risks** with owners. A state of "no evidence of intrusion" differs from "evidence of a clean system."

### Recovery Gates (Authorization Decision Points)

| Gate | Criteria to Confirm | Evidence Types |
|---|---|---|
| **G1 — Containment** | Known attack paths are isolated/remediated enough to attempt recovery. | Firewall/IAM diffs, token revocation proof, isolation state, safe retest. |
| **G2 — Trusted foundation** | Source images, IaC, management, and keys for recovery are verified. | Artifact digests/signatures if applicable, provenance, baseline config, effective permissions. |
| **G3 — Trusted data** | Restore point selected, integrity verifiable, data-loss impact assessed. | Backup jobs, snapshot metadata, test restore results, data checks. |
| **G4 — Functional readiness** | Essential business flows and service dependencies work under agreed conditions. | Smoke/integration tests, health, error rates, reconciliation results. |
| **G5 — Security readiness** | Identity controls, logging, monitoring, and detections operate. | New privileges, MFA, audit ingest, synthetic detections, scans, config reviews. |
| **G6 — Go-live approval** | Authorized role approves reopening scope, rollback plan, and monitoring. | Decision record, limitation list, owners, timestamps, monitoring plan. |

Each gate can hold status **PASS**, **FAIL**, **INCONCLUSIVE**, or **NOT_APPLICABLE** with rationale. An accepted risk exception must be logged separately rather than converting a FAIL into PASS. If approving limited recovery with incomplete evidence, state explicitly what may run, protective measures, and escalation/revocation triggers.

## 4. Planning Priority-Based Recovery

All resources cannot recover simultaneously under constrained capacity. Prioritize using **business impact analysis**, inter-system dependencies, security risk level, and step feasibility.

| Service Group | Considerations | Illustrative Priority |
|---|---|---|
| **Identity/DNS/PKI/secret management** | Foundational for authentication, access, and secure operation of other services. | Must guarantee trustworthiness before relying on them to recover workloads. |
| **Logging and detection** | Needed to observe incidents, catch re-intrusion, and record reopening evidence. | Restore or establish alternate monitoring early, before opening broad traffic. |
| **Data platform** | Often the data consolidation point requiring transactional consistency. | Recover per dependencies and verify schemas, transactions, and privileges before apps. |
| **Core applications** | Functions delivering direct business value. | Reopen by critical flows and minimum viable service criteria. |
| **Supporting/batch systems** | Can wait longer if not causing cascading impact. | Execute after foundational systems and core business flows pass gates. |

For example, ordering depends on IdP, API gateway, key vault, database, and payment systems. If the database recovers while API credentials remain unsafe, turning the API back on risks re-intrusion; if payment isn't reconciled, replaying orders risks double charges. Each step needs **dependency ordering, owner, pass criteria, and stop conditions**.

### Recovery Scenario Models

- **Clean rebuild:** rebuild VMs/containers or services from trusted images and IaC, then import verified data; generally suitable when old hosts cannot be guaranteed clean.
- **Backup/snapshot restore:** restore data or configs from a selected point with integrity, security, and consistency checks.
- **Failover:** shift to a standby site/region/cluster after verifying the standby environment does not share the same intrusion path.
- **Reprovision credentials/identities:** rotate and revoke keys, tokens, certificates, and passwords when incident-involved.
- **Degraded mode:** provide minimal functionality with reduced privileges and access paths while other components remain under investigation.
- **Manual fallback:** business-accepted manual workflow recording transactions for later reconciliation.

Select options via risk assessment. Never prioritize the fastest restore if it brings malware or hijacked privileges back.

## 5. Recovery Workflow from Isolated Environment to Acceptance

~~~mermaid
flowchart TD
    A["Define scope, RTO/RPO, priorities"] --> B["Assess containment, clean sources, and evidence"]
    B --> C{"Eligible for trial recovery?"}
    C -->|No| D["Remediate, preserve evidence, or grant bounded exception"]
    D --> B
    C -->|Yes| E["Build isolated environment from trusted foundation"]
    E --> F["Restore verified data / secrets / configs"]
    F --> G["Test integrity, business logic, privileges, and logs"]
    G --> H{"Technical and security criteria met?"}
    H -->|No| I["Keep isolated, investigate, and fix"]
    I --> E
    H -->|Yes| J["Canary, phased traffic open, heightened monitoring"]
    J --> K{"Stable with no reinfection signs?"}
    K -->|No| L["Halt expansion, rollback/isolate, investigate"]
    L --> I
    K -->|Yes| M["Acceptance, handoff, track residual risks"]
~~~

### Step 1 — Scope Containment and Evidence Preservation

Tie the recovery plan to incident ID, timeline, asset inventory, data scope, symptoms, and current investigative findings. Before deleting/reimaging suspected sources, coordinate with IR/forensics to preserve logs, snapshots, memory/disk images, or needed artifacts per plan and authority. Record collector, timestamp, origin, storage method, and access controls.

Taking a snapshot **does not by itself prove** evidence is valid or complete. Retention may be required across APIs, control planes, SIEM, EDR, and providers; pick methods preserving critical traces. Exact necessity and retention depend on investigative context and applicable legal obligations.

### Step 2 — Confirm Re-Intrusion Paths Are Addressed

If caused by an exposed secret, revoke active keys, tokens, and sessions; if caused by a software flaw, patch or block known exploit paths; if caused by an improper IAM role, fix permissions and inspect trust-policy links; if caused by a compromised admin account, verify potentially altered identities and configs.

Checking one host and finding "no malware file anymore" cannot conclude the entire environment is clean. Attackers may have created accounts, altered scheduled tasks, modified key policies, added OAuth grants, or planted persistence elsewhere. Sweep according to investigation findings, threat model, and related asset scope.

### Step 3 — Build Clean, Isolated Foundation

When old hosts cannot be trusted, prefer rebuilding fresh from trusted images and reviewed configs. Create a recovery environment with restricted ingress/egress, separated admin accounts, and only channels needed for testing. Verify OS configuration, patches, IAM, networking, secret injection, logging, and deployment artifacts.

Keep isolation active until required gates pass; **never connect** freshly restored systems by default to production networks or shared backup sources that may be compromised.

### Step 4 — Restore Data to a Defined Restore Point

Select the restore point based on the most reliable earliest impact timestamp, change history, and acceptable data loss. Restore into an isolated environment to check integrity, structure, and critical contents. For databases, consider transaction consistency, cross-service snapshots, replication lag, and unsynchronized records.

If only backups taken after suspected intrusion exist, do not assume they are clean. Selectively restore data, rebuild systems from clean foundations, and inspect data before moving to the new environment. Procedures require business owner sign-off on data accuracy, not solely database operators.

### Step 5 — Verify Functionality and Security

Run smoke tests, integration tests, and essential business scenarios. Simultaneously assess security config, runtime versions, effective permissions, secrets, audit logs, and detection rules. Verify authorized test events travel from source to monitoring and reach on-call responders.

An HTTP 200 health check only proves an endpoint answers; it does not prove business transactions, authentication, authorization, or data integrity hold.

### Step 6 — Phased Service Opening

Use canaries, traffic shifting, limited user cohorts, or read-only modes before enabling writes if appropriate. Set thresholds on traffic, latency, errors, IAM anomalies, integrity anomalies, and alert counts. Designate who decides stop/rollback upon breach. If old infrastructure remains suspected infected, never automatically route traffic back there on rollback.

### Step 7 — Acceptance and Operations Handoff

Transition to normal operations only after evidence meets approved criteria and authorized roles accept remaining limitations. Archive final asset states, test results, timelines, open risks, re-granted permissions, monitoring status, and next review schedule.

Operational recovery may finish while **incident investigation, notification obligations, or post-incident reviews continue**. Avoid confusing service acceptance with declaring all incident work closed.

## 6. Reliability of Backups and Restore Points

Backups support recovery, yet safety must be proven **before**, **during**, and **after** an incident.

| Verification Question | Usable Evidence |
|---|---|
| Do backups exist, cover the right data, and complete cleanly? | Backup catalog, job status, asset IDs, schedules, dataset manifests. |
| Could backups have been altered or encrypted by the attacker? | Access rights, retention locks if present, delete/modify audits, timestamps, compromise scoping. |
| Can backups be read and decrypted? | Test restores, key state, decryption rights, properly protected key sources. |
| Is the selected restore point clean enough? | Incident timeline, audit events, sampled data/artifact analysis, trusted baseline. |
| Is data consistent? | Transaction checks, integrity constraints, appropriate checksums, count and business reconciliation. |
| Do backups restore all dependencies? | Configs, schemas, certificates, secrets, metadata, deployment manifests, required infrastructure. |
| Can recovery targets be met? | Timed restore tests measuring duration, capacity, errors, dependencies, and realistic conditions. |

**Immutable backups** or time-locked retention reduce the chance an attacker alters/deletes stored data, yet do not guarantee all backups are clean: sources may be infected before writing, other permissions/keys may be hijacked, or data may already be deleted/corrupted beforehand. Assess the entire creation, storage, decryption, and restore chain.

### Data Loss and Reconciliation Example

Suppose a system records orders until 10:20, yet the last safe snapshot is at 10:05. With an approved RPO of 15 minutes, nominal rollback equals 15 minutes. However, do not immediately claim RPO met if system clocks drift or transactions in that window remain undetermined.

Reconcile orders, message queue events, external payment provider states, and idempotency keys. Replaying messages can create duplicate transactions if processors are non-idempotent; define replay order and conditions. Business owners must confirm lost record counts, manual fixes needed, customer obligations, and reconciliation workflows.

### Backups and Legal Evidence

If backup data serves as investigative evidence, restoring, deleting, or overwriting may impair analysis. Coordinate ahead with investigators and authorized roles on evidence copies, access rights, retention, and sensitive data handling. Never assume an operational backup automatically satisfies all chain-of-custody requirements.

## 7. Preventing Reinfection When Restoring Assets and Identities

### 7.1. Servers, VMs, and Workloads

For potentially compromised hosts, in-place cleanup may miss persistence or altered configurations. Where appropriate, rebuild from verified, updated images, then import **necessary data** per an allowlist. Never restore unverified scheduled tasks, local accounts, startup scripts, or configurations verbatim.

When using golden images, verify image ID/digest, build history, signatures/provenance if used, patch levels, and appropriate scanners. Ensure auto-scaling templates, serverless artifacts, or deployment manifests do not continue spawning outdated assets.

### 7.2. Identities and Secrets

For compromise incidents, identify all affected principals and sessions: users, workload identities, service accounts, API keys, OAuth consents, federation trusts, certificates, CI/CD tokens, and break-glass accounts. Steps may include revoking sessions, rotating tokens/secrets, forcing re-authentication, fixing permissions, strengthening MFA controls, and reviewing third-party grants.

**Changing a password does not necessarily revoke existing tokens or sessions**; verify each platform's enforcement semantics. When rotating encryption keys, account for old data/backups still using which keys, decryption paths, and downtime risk. Avoid disabling keys before confirming consequences and recoverability.

### 7.3. Cloud, Kubernetes, and Managed Services

In IaaS, customer teams typically manage guest OS, applications, and most tenant configs; the CSP protects provider-responsible infrastructure layers. For managed Kubernetes, clarify who manages the control plane, node pools, add-ons, secrets, workload images, and access policies. For PaaS/SaaS, customers usually manage tenant settings, identities, integrations, and data within supported bounds, while providers operate committed service layers.

When needing evidence for customer-unobservable layers, use service documentation, contracts, assurance reports, or official support communications within scope. **Do not infer that a CSP certification proves a customer tenant or application recovered safely.**

### 7.4. Supporting Systems and Supply Chain

A newly built system can be re-compromised via old CI/CD runners, hijacked artifact registries, altered DNS, untrusted webhooks or plugins, or uninspected partner endpoints. Recovery dependency lists must cover code delivery paths, secrets, network egress, backup agents, remote management, and third-party accounts with access.

## 8. Recovery Assurance: Pre-Traffic Verification Suite

Organize checks across both **security** and **serviceability**, recording results separately.

| Check Group | Example Criteria | Method / Evidence |
|---|---|---|
| **Clean foundation** | Assets built from approved images, IaC, or releases; no known persistence paths. | Resource lists, artifact digests, config diffs, review and technical scan results. |
| **Flaws and root cause** | Relevant exploit paths fixed or effectively blocked. | Patches/builds, configs, safe re-tests, change tickets. |
| **Identity/privileges** | Exposed tokens disabled; needed privileges minimized; MFA/SSO proper. | Identity inventory, session revocations, policy diffs, access reviews, permission tests. |
| **Data** | Restored to selected point; consistency and reconciliation meet business conditions. | Backup catalogs, restore results, checksums, integrity queries, business sign-off. |
| **Networking** | Only approved connection paths; no suspicious management or trust paths. | Network policy/firewall diffs, routes, flow logs, authorized reachability tests. |
| **Logging/detection** | Critical audits reach central sink, detection rules active, on-call present. | Synthetic events, SIEM queries, alerts/tickets, ingestion lag. |
| **Application** | Primary business flows meet functional and performance conditions. | Integration tests, smoke tests, error rates, latency, traces/logs. |
| **Recoverability** | Backups and rollback/recovery paths match plan. | Restore drills/checks, rollback rehearsals, approved runbooks. |
| **Remaining limits** | Incomplete items logged, approved, and tracked. | Exception/risk register, owners, due dates, acceptance conditions. |

Understand **verification limitations**. A clean scan does not prove the entire system is clean; a checksum query does not prove every business transaction is right; one successful synthetic alert does not prove every attack technique is detectable. Conclusions must state scope, time, and evidence sources.

### Testing Privileges in the Recovered State

Do not merely verify admins can log in. Verify regular users lack unexpected new privileges, service accounts hold only needed rights, cross-region/account connections obey trust policies, and sensitive APIs deny invalid access. Use test accounts and approved safe checks to verify behavior.

### Testing Logging Upon Reopening

Confirm telemetry still flows when workloads provision anew or shift regions/clusters. A system may recover functionally yet drop audits because agents are missing, connectors lack permissions, or log sinks still point to isolated accounts. Emit non-sensitive test events, trace from source to destination, and test critical-behavior alerts.

## 9. Phased Recovery and Go/No-Go Decisions

For critical systems, divide into stages:

1. **Isolation validation:** clean environment stays isolated; run scans, secret checks, data checks, and functional checks with safe inputs.
2. **Restricted service:** grant access to identified staff/test cohorts; restrict external integrations, write rights, and traffic as needed.
3. **Controlled release:** open partial traffic; watch error rates, data, authentication, latency, network behavior, and re-intrusion alerts.
4. **Full service:** increase traffic and enable approved functions; maintain planned heightened monitoring.
5. **Operational handover:** hand over to normal ops once incident lead and business owner approve closing the heightened phase.

Go/no-go thresholds must suit each service. One example might require: 100% of in-scope test payment flows pass, zero unexplained severe security alerts during testing, every mandatory logging service shows verified events, message queue backlogs reconciled, and on-call readiness confirmed. These are **illustrative** criteria requiring operational approval.

### When Signs of Re-Intrusion Appear

If malicious connections, rogue privileges, or incident-related integrity errors surface during reopening: **halt traffic expansion, return affected resources to restricted/isolated mode per runbook, preserve new evidence, and reassess scope and cause**. Rollback decisions must verify trustworthiness of the rollback target, never auto-reverting to old compromised systems.

Escalation procedures must name roles and on-call contacts. In emergencies, technical teams need clarity on who can execute immediate protective actions and who must be notified/approve per policy.

## 10. RACI and Communication During Recovery

Recovery is usually cross-team work. A single clear accountable owner per decision prevents teams from assuming another team is validating the risk.

| Role | Typical Responsibilities |
|---|---|
| **Incident Commander / Incident Lead** | Coordinate, lock situation status, manage decisions, comms channels, and transition phases. |
| **Security/Incident Response** | Assess re-intrusion risk, containment/eradication conditions, security checks, and evidence preservation. |
| **Platform/Cloud Operations** | Build clean infrastructure, restore, apply config changes, monitor runtime, execute rollbacks. |
| **Application Owner / Engineering** | Confirm functionality, dependencies, transactions, release versions, and business conditions. |
| **Data Owner / DBA** | Select/verify restore points, integrity, data reconciliation, and data loss levels. |
| **Business Service Owner** | Set priorities, minimum viable service, accept operational results and business impact. |
| **Risk/Legal/Privacy/Communications** | Engage when reporting, data protection, legal, or stakeholder comms obligations apply. |
| **CSP/MSP/Third party** | Support or execute contracted duties, supply required data/outputs. |

For multi-owner systems, create a dedicated **Responsible, Accountable, Consulted, Informed (RACI)** matrix for database restores, credential rotations, traffic opening, acceptance, and risk acceptance. Assign the actual *accountable* person per real workflow—never assume security owns every decision.

### Communicating with Stakeholders

Recovery notices should distinguish: which services are live, which functions remain restricted, which data/transactions remain unreconciled, confidence in preventing re-intrusion, next review time, and support contacts. Avoid claiming "fully recovered" merely because the app answers requests, or citing unverified data-loss numbers.

If personal data, customers, vendors, or notification duties are involved, coordinate with proper teams based on real legal/contractual grounds. Technical recovery does not automatically end reporting or evidence preservation duties.

## 11. Evidence Record of a Recovery Event

A recovery record can live in incident management or GRC tools. The following is an **illustrative YAML** linking status, tests, decisions, and evidence—not a direct configuration for any specific tool:

~~~yaml
incident:
  id: "IR-RECOVERY-EXAMPLE-026"
  service: "orders-api"
  environment: "production"
  incident_class: "suspected_compromised_workload"
  scope_confirmed_at_utc: "2026-11-28T02:30:00Z"

objectives:
  rto_minutes: 240
  rpo_minutes: 15
  minimum_viable_service:
    - "View order status"
    - "Create test order via safe workflow"

recovery:
  strategy: "clean-rebuild-and-verified-restore"
  target_environment: "isolated-orders-recovery"
  source_image_digest: "sha256:example-not-a-real-digest"
  backup_restore_point_utc: "2026-11-28T02:15:00Z"
  backup_integrity_verified: true
  data_reconciliation_complete: false
  credentials_rotated: true
  suspicious_sessions_revoked: true

verification:
  platform_baseline_pass: true
  required_security_logs_verified: true
  identity_access_test_pass: true
  application_smoke_test_pass: true
  business_data_integrity_pass: false
  monitoring_owner_acknowledged: true
  production_traffic_enabled: false

assessment:
  result: "FAIL"
  reason: "Order data reconciliation incomplete"
  remediation_owner: "Orders Data Owner"
  next_action: "Reconcile payment events and retry queue before enabling writes"

evidence:
  - "secure-evidence/IR-RECOVERY-EXAMPLE-026/asset-inventory"
  - "secure-evidence/IR-RECOVERY-EXAMPLE-026/restore-report"
  - "secure-evidence/IR-RECOVERY-EXAMPLE-026/identity-checks"
  - "secure-evidence/IR-RECOVERY-EXAMPLE-026/transaction-reconciliation"

approval:
  incident_lead: "Incident Commander"
  business_owner: "Orders Service Owner"
  go_live_decision: "NO_GO"
  review_required: true
~~~

Timestamps, IDs, booleans, and team names are **hypothetical for this lesson**. Even with a clean foundation, rotated privileges, and passing smoke tests, incomplete data reconciliation makes overall acceptance **FAIL** and the current decision **NO_GO**. If restricted read-only access is requested, a separate decision with approved scope/conditions must be issued.

### Minimum Evidence to Retain

A recovery record should reference:

- **Incident ID, asset/service IDs, scope, and timeline:** UTC time sources, collectors, resource links.
- **Objectives and decisions:** RTO/RPO, business priorities, chosen option, approvers, and rationale.
- **Recovery sources:** image/build, IaC version, backup ID, restore point, and source check results.
- **Execution results:** change tickets, runbook steps, before/after versions, errors, and any rollbacks.
- **Technical results:** security configs, IAM, network, vulnerability checks, logging/detection, health, and data.
- **Business results:** critical flow tests, transaction reconciliation, verified data loss, remaining limits.
- **Findings and exceptions:** statuses, residual risks, owners, deadlines, and retest results.
- **Transition approval:** go/no-go, signatories, timestamps, accepted recovery level, and monitoring plan.

Evidence may contain sensitive data and investigative details; store in an access-controlled repository with access logs and proper retention. Never embed credentials, customer data copies, or full forensic artifacts in broadly shared reports.

## 12. Measuring Recovery Quality with Verifiable Metrics

| Metric | Measurement Goal | Verification and Limitations |
|---|---|---|
| **Actual recovery duration** | Actual time to meet defined business conditions. | Start milestone, end conditions, timeline, owner sign-off; do not use VM boot time. |
| **RTO achievement** | Whether service met its time target. | Compare duration against approved RTO for that exact service and function tier. |
| **Actual data recovery gap** | Rolled-back or unreconciled missing data interval. | Backup point, event ledger, reconciliation results; never rely solely on snapshot timestamps. |
| **RPO achievement** | Whether data loss stayed within permitted bounds. | Compare actual data outcome against RPO; mark unknown if unreconciled. |
| **Recovery test pass rate** | Share of technical/business criteria passing within test scope. | Report FAIL/INCONCLUSIVE separately, noting mandatory vs unexecuted tests. |
| **Clean-state coverage** | Share of assets verified from trusted sources, privileges, and baseline. | Reconcile against inventory; newly scaled nodes remain in scope. |
| **Reinfection/recurrence signal** | Any signs of re-intrusion or similar defects post-reopen? | EDR/SIEM, audit logs, threat hunting, observation window; no alerts does not guarantee clean. |
| **Open residual risks** | Unresolved risks, priorities, and exception age. | Risk register, owners, approvers, deadlines, review triggers. |
| **Exercise readiness** | Are runbooks and recoverability exercised periodically per risk? | Tabletop/restore test outputs, untested areas, improvement actions. |

For honest recovery reporting, separate **measured recoverability** from **unverified limitations**. A staging drill confirms restore procedures yet cannot definitively prove production RTO if capacity, configs, dependencies, or traffic differ significantly.

## 13. Practice Scenario: Ransomware on an Invoicing System

A company runs an invoicing system on three VMs and a managed database. An operator detects unauthorized encryption on one VM, while cloud audits show a high-privilege account recently created a new access key and altered backup policies. Infrastructure confirms the latest backup decrypts and proposes restoring the VM verbatim from snapshot and reopening database connectivity to meet RTO.

Initial facts:

- The affected VM is isolated; not all accounts/secrets the attacker may have accessed are known.
- The latest VM snapshot was created **after the earliest suspected intrusion time**.
- A pre-incident approved golden image exists, and database backups reside in another account.
- The cloud backup account still shares a trust relationship with the compromised account.
- Business urgently needs to view invoices, though creating new invoices can be paused temporarily.
- SIEM has not yet received logs from the new recovery environment.

### Questions

1. Should the VM be restored verbatim from the latest snapshot and opened to production immediately? Why or why not?
2. Which re-intrusion paths and evidence sources must be checked?
3. How can minimal service be provided to balance business urgency and safety?
4. What conditions and evidence suffice to restore invoice creation?

### Solution Approach

**1. Preserve evidence and investigate scope.** Preserve VM evidence, permission and backup policy change audits, access key creation history, connections, and relevant snapshots per procedure. Identify principals able to access servers, databases, backups, and deployment pipelines. Do not delete investigative data before an appropriate decision.

**2. Do not immediately trust the latest snapshot.** A VM snapshot taken after intrusion indicators risks containing persistence or planted configurations. Prefer building a fresh VM from the verified golden image, patching and hardening; import only verified data/configs. Verify trustworthiness of the golden image source and build system.

**3. Inspect identities and supply chain.** Revoke rogue access keys and related sessions; review trust relationships with the backup account, key policies, admin accounts, and application credentials. If the backup account was not truly independently protected, re-verify its access rights and operation history before using backups.

**4. Recover inside an isolated zone.** Stand up a connectivity-restricted environment, inspect database backups, pick a safe restore point from the timeline, restore into testing, and verify integrity. Reconcile invoice lists and transactions around the incident timestamp; note missing data or items needing manual handling.

**5. Restore minimal functionality if approved.** Consider offering **read-only mode** over verified data in a clean environment, with least privilege, restricted users, and a risk-acceptance decision. Do not enable invoice creation while data is inconsistent or logging/detection is unready.

**6. Fix and verify logging.** Reinstall/route audits from the new system, generate controlled test events, confirm SIEM receives them, alerts reach on-call, and no new intrusion signs appear during the evaluation window.

**7. Go/no-go for write functionality.** Enable only once IAM, network, image/baseline, integrity, business logic, logging, and monitoring meet criteria; business owner and incident lead approve. Run canaries, watch errors/alerts, and stay ready to isolate if anomalies return.

### Illustrative Decisions

| Condition | Initial Hypothetical State | Conclusion |
|---|---|---|
| Fresh VM from clean source | Not deployed | Do not use suspected compromised VM snapshot as sole trusted source. |
| Cloud permissions and backup trust | Unverified | Re-intrusion risk exists; close before opening broad connections. |
| Database backup | Decryptable; unreconciled | Insufficient evidence on restore point and data. |
| Logging environment | SIEM not receiving events | Fails observability criteria. |
| Invoice read demand | Urgent need | Restricted option may be evaluated with authorized approval. |
| Invoice creation function | Gates unmet | NO_GO for write functionality until retested and approved. |

This is an exercise in **evidence-based decision-making**: business urgency shapes recovery order and minimal service scope, yet never eliminates requirements to verify threats, data, and controls.

## 14. Common Mistakes in Recovery

| Mistake | Consequence | Fix |
|---|---|---|
| Closing the incident as soon as the app runs again. | Persistence, hijacked privileges, or corrupted data may remain. | Set gates across foundation, IAM, data, logging, and business sign-off. |
| Restoring whole hosts from post-intrusion snapshots. | Reintroduces malware or malicious configurations. | Evaluate timeline, prefer clean rebuilds, and verify imported data. |
| Opening traffic before checking logs and detections. | Re-intrusion goes unnoticed. | Test pipelines and alerts before expanding, with heightened monitoring. |
| Treating backup job success as proof of recoverability. | Backups may be corrupt, incomplete, or undecryptable. | Rehearse restores, check integrity and dependencies. |
| Changing passwords while ignoring related tokens/roles. | Attackers keep using surviving sessions or privileges. | Review all identities, trusts, keys, and revocation mechanisms. |
| Failing over to a standby sharing exposed privileges. | Compromise shifts to the standby environment. | Verify credential separation and effective privileges before failover. |
| Not reconciling transactions when replaying queues. | Duplicate payments, missing orders, or inconsistent data. | Check idempotency, ledgers, reconcile, and get data owner approval. |
| Measuring only VM boot time for RTO. | Misreports actual business availability state. | Define start/end milestones and service-level conditions. |
| Failing to preserve investigative artifacts before reimaging. | Loses root-cause proof and legal reconcilability. | Preserve evidence per runbook and authority before destructive acts. |
| Auto-rolling back to old suspected compromised systems. | Reopens the intrusion path. | Set rollback targets to trusted/isolated points and define no-go workflows. |
| Accepting risks without deadlines or owners. | Unremediated gaps are forgotten post-go-live. | Risk register with approvers, deadlines, remediation, and reviews. |
| Never rehearsing recovery. | Discovering incompatible backups/secrets/apps only during an incident. | Test restores on risky scenarios, update runbooks, and re-verify. |

## 15. Recovery Acceptance Checklist and Self-Assessment Exercises

Before deciding to reopen services, security assurance practitioners should verify:

1. **Scope:** Are Incident ID, affected asset lists, and data sources complete enough to decide? Are remaining unknown limits documented?
2. **Cause and containment:** Are known re-intrusion paths addressed or controlled sufficiently for the approved recovery scope?
3. **Trusted sources:** Do chosen images, IaC, artifacts, backups, keys, secrets, and admin environments have provenance and safety evidence?
4. **Evidence preservation:** Were snapshots, logs, timelines, and investigative data saved under proper authority before delete/rebuild actions?
5. **Data:** Are restore points, consistency, missing transactions, replay safety, and external system reconciliations confirmed?
6. **Functionality:** Were minimum viable business flows and all required dependencies tested in the target environment?
7. **Security controls:** Do IAM, MFA, session/token revocations, network segmentation, patches, hardening, audit logs, and detections meet criteria?
8. **Post-reopen observation:** Are canaries, stop thresholds, telemetry sources, on-call responders, and isolation/rollback plans to trusted states ready?
9. **Targets:** Are RTO/RPO reported via proper measurement and reconciliation, without marking incomplete data as met?
10. **Decision:** Who approved go/no-go, at what service level, and do remaining exceptions/risks have owners and deadlines?
11. **Handoff:** Have operations and business teams received timelines, limitations, evidence, emergency contacts, and review schedules?
12. **Improvement:** Were drill/incident outcomes turned into runbook, backup, IAM, architecture, logging, and follow-up test updates?

### Short Scenario Question

A service meets its RTO target because the application comes back online in 2 hours, beating the 4-hour mark. However, logging fails to capture admin access and no one verified whether the backup restored predates the intrusion. Can full Recovery acceptance be concluded?

**Hint:** Not yet. The time target was met for measured operational scope, yet **G3 — trusted data** and **G5 — security readiness** lack adequate evidence. Keep those gates failed or inconclusive, limit service if needed, and complete checks before approving full recovery.

**A Recovery process delivers assurance value when the system does not merely come back online, but proves recovery sources are trusted, data and functions are accurate, re-intrusion paths are controlled, monitoring is ready, and all risk-acceptance decisions trace cleanly to evidence.**
