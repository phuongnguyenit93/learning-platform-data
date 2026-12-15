# Recovery Evidence: Proving System Recoverability After Disaster

## 1. What Is Recovery Evidence?

**Recovery evidence** is the traceable, inspectable, and re-evaluable body of proof demonstrating that a system or business process **can recover or actually did recover** under predefined conditions, scope, and limitations. Evidence does not merely describe a disaster recovery (DR) plan; it records **actions executed, states achieved, data restored, actual durations, and active security controls**.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is building evidence-based assurance that systems satisfy security objectives—from risk analysis, requirements, and security controls to testing, auditing, findings, and remediation. Therefore, the core question is never "do we have backups?" Rather, it is:

1. **Recover what?** Which services, data, environments, customers, and dependencies are in scope?
2. **Recover to what objectives?** Which RTO, RPO, minimum service levels, and acceptance criteria were approved by whom?
3. **How thoroughly tested or executed?** What did exercises, restore tests, or real incidents prove?
4. **Still secure post-recovery?** Do identities, privileges, encryption, networking, logging, secrets, and integrity meet baseline?
5. **Who verified it and where is the proof?** Are there independent data, timestamps, logs, business checks, decisions, and retests?

**Backup success does not equal recovery success.** A snapshot marked `completed` only proves the storage system reports running a backup task; it does not prove the snapshot decrypts, data is consistent, applications start, dependencies align, data meets RPO, or customers can access the service.

### Learning Objectives

After this lesson, learners can:

- Define recovery claims and the types of evidence needed to support each claim.
- Design a traceability matrix of **requirement → control → test → observed result → evidence record**.
- Measure RTO/RPO from business-meaningful milestones and recognize metric limitations.
- Evaluate restores, failovers, failbacks, data consistency, and post-recovery security posture.
- Organize evidence with chain of custody, access controls, freshness, and reproducibility.
- Classify PASS/FAIL/UNKNOWN/EXCEPTION and track findings until retest succeeds.

## 2. Distinguishing Plans, Capabilities, and Recovery Evidence

| Element | What Does It Prove? | What Does It Not Prove by Itself? |
|---|---|---|
| **DR plan / runbook** | Procedures, authorities, and action ordering are documented | Whether procedures execute or meet RTO/RPO |
| **Backup policy** | Required schedules, retention, encryption, and destinations | Whether backups exist, are readable, or restore |
| **Backup job success** | A single backup run succeeded per tooling | Whether data, keys, apps, and dependencies restore properly |
| **Restore test** | Data or service restored in a specific test | Whether all production workloads or disaster regions recover |
| **Failover test** | Service can shift to standby within test scope | Safe failback, zero split-brain, or zero data loss |
| **Business acceptance** | Business owner confirmed functional and data criteria at test time | Whether unaddressed security risks remain |
| **Post-recovery security check** | Inspected controls match baseline state | Whether vulnerabilities or compromises exist outside checked scope |
| **Recovery evidence package** | Links requirements, actions, measurements, and scoped conclusions | An absolute guarantee for future recoveries |

Distinguish **evidence of capability** (proof from exercises and readiness checks) from **evidence of execution** (proof from a live recovery event). Successful drills boost confidence, yet changes to architecture, staff, keys, or providers can render old results unrepresentative.

## 3. Starting from Business Impact Analysis and Recovery Objectives

**Business Impact Analysis (BIA)** defines outage impacts, priorities, dependencies, availability needs, and data requirements. Recovery evidence must anchor to approved requirements rather than cherry-picking flattering metrics after a test.

### Key Concepts

- **RTO (Recovery Time Objective):** target time window to restore a defined service tier or business operation post-disruption. Must state **start point, end point, and recovered-service criteria**.
- **RPO (Recovery Point Objective):** maximum acceptable data loss in time, relating to the latest recoverable data point relative to a defined disruption milestone. Verification requires proving what data actually committed and restored.
- **MBCO (Minimum Business Continuity Objective):** minimum product/service level or capacity acceptable during disruption per BIA policy.
- **MTPD/MAO:** maximum outage duration the business can endure as defined by the organization—not merely another label for RTO.
- **Recovery tier:** grouping of services sharing similar criticality, time, and data needs.

### Examples of Approved Objectives

| Service | Business Scope | RTO | RPO | Acceptable Recovery Criteria |
|---|---|---|---|---|
| Payment API | Payments and status lookups | 120 minutes | 5 minutes | Valid transactions execute/query without duplicates; auditing active |
| Order service | Order intake and tracking | 4 hours | 15 minutes | API and data consistent with inventory per approved limits |
| Reporting | Non-real-time internal reports | 24 hours | 24 hours | Reports generated from valid snapshots |
| IAM/admin plane | System administration and emergency rights | Per dedicated BIA | Per data/config type | Controlled access and proper auditing available |

*Figures in the table are educational assumptions.* Some systems tolerate near-zero data loss, or disallow restoring past suspected compromise points. Version BIAs and store authorized approvals to avoid shifting interpretations post-incident.

### Defining Measurement Boundaries

If servers boot in 45 minutes yet the database is inconsistent and users cannot transact, **45 minutes is not the Payment service's actual RTO**. Clearly define when the BIA-accepted service level is reached; if security and fraud checks are mandatory before opening traffic, their execution time belongs inside recovery duration.

For RPO, the latest backup timestamp is insufficient. Pinpoint the **evidenced actual recovery point**: log sequences, transaction watermarks, journal offsets, snapshot consistency, restored records, and reconciliation against authoritative sources.

## 4. Required Recovery Claims

A **recovery claim** is an assertion concrete enough to be tested and concluded.

| Recovery Claim | Verification Question | Suitable Evidence |
|---|---|---|
| **Recoverability** | Are backups/snapshots readable and restorable to usable state? | Restore jobs, checksums, logs, DB/app checks |
| **Time objective** | Did the service recover within RTO at committed tier? | Incident timeline, start/end events, acceptance records |
| **Data loss objective** | Is data loss within RPO limits? | Commit/replay watermarks, source/recovered comparisons |
| **Consistency** | Do components observe a consistent business state? | DB checks, queue offsets, transaction reconciliation |
| **Security baseline** | Are IAM, secrets, networking, TLS, auditing, and encryption effective? | Runtime configs, negative tests, logging pipelines |
| **Dependency readiness** | Are DNS, IdP, KMS, registries, storage, networking, and partners working? | Dependency checks, end-to-end business tests |
| **Failover safety** | Does shifting regions/sites prevent unauthorized concurrent processing? | Fencing, routing, leader state, split-brain tests |
| **Failback safety** | Can operations return to primary without losing data or overwriting state? | Sync, change approvals, checksums, failback tests |
| **Operational readiness** | Are owners, runbooks, contacts, and emergency rights available? | Rosters, tabletop/paging tests, execution records |
| **Auditability** | Can the trail of decisions and changes be reconstructed? | Audit events, decision logs, evidence indexes, access reviews |

A claim typically requires multiple evidence sources. "Secure recovery" cannot be proven by HTTP 200 alone, since an endpoint might respond while using wrong credentials, exposing public endpoints, or dropping access logs.

## 5. Scoping Assets and Dependencies

Before testing DR, build a **recovery inventory** mapping assets and services to recovery strategies:

- **Business processes:** functions, data owners, customer groups, MBCO, and priority tiers.
- **Applications:** APIs, background workers, service mesh/ingress, scheduled jobs, feature flags, and configs.
- **Data:** databases, object storage, block volumes, queues, event streams, stateful caches, snapshots, and keys.
- **Orchestration:** Kubernetes clusters, VMs/hosts, container image registries, IaC, deployment controllers, DNS/LBs.
- **Identity:** IAM roles, IdP, workload identity federation, break-glass accounts, certificates, and service accounts.
- **Networking and failure domains:** regions, zones, VPCs/VNets, private links, firewalls, routing, and external providers.
- **Observability:** audit logs, metrics, alerts, SIEM/detection, trace pipelines, and evidence vaults.
- **Recovery infrastructure:** backup repositories, vaults, immutable copies, isolated restore environments, automation, and spares.

### Dependency Graph

```mermaid
flowchart TD
    A["Payment API"] --> B["Service identity / IAM"]
    A --> C["Database"]
    A --> D["Message queue"]
    A --> E["KMS / Secret manager"]
    A --> F["DNS / Load balancer"]
    B --> G["Identity control plane"]
    C --> H["Backup / replicated data"]
    D --> I["Queue persistence / replay"]
    E --> J["Key access / escrow controls"]
    A --> K["Audit and monitoring"]
    L["Recovery coordinator"] --> A
    L --> H
    L --> I
    L --> G
    L --> K
```

Diagram is illustrative only. In live systems, a dependency can be both a recovery tool and a **single point of failure**. For instance, backups may be encrypted while decryption keys live only in the outage region—a major gap even when backup snapshots sit in another region.

Version **the dependency graph** alongside each test. Last year's DR test ceases to represent the system if this year added queues, changed secret management, or migrated platforms.

## 6. Traceability Matrix from Requirements to Evidence

Credible evidence is never a pile of disconnected screenshots. It must trace an authorized requirement through checks to observed states.

| Rule ID | Requirement | Observation Source | Mandatory Check | Supportable Conclusion |
|---|---|---|---|---|
| **DR-01** | Backups fall within approved retention and scope | Inventory, backup policy, backup records | Reconcile assets vs. existing backups | Standby data source covers scope or lacks coverage |
| **DR-02** | Backups restore and decrypt in authorized environment | Restore events, keys, checksums | Execute restore and read data | Sample backup can restore |
| **DR-03** | Service meets approved RTO | Incident/exercise timeline | Measure through business acceptance | Observed recovery time vs. RTO |
| **DR-04** | Data meets RPO | Commit markers, replay state, reconciliation | Compare recovery point vs. disruption time | Observed data loss |
| **DR-05** | Recovered system holds consistent data and business logic | DB/queue/application checks | Execute transactions and reconcile | Functional/consistency within tested scope |
| **DR-06** | Security controls meet baseline | IAM, KMS, networking, auditing, configs | Runtime readbacks and negative tests | Post-recovery security baseline |
| **DR-07** | Failover/failback creates no duplicate processing | Leader/routing state, writes, reconciliation | Controlled failover/failback tests | No split-brain observed in test |
| **DR-08** | Authorized personnel approve recovery/cutover | Runbooks, decision records, approvals | Review execution evidence | Coordination procedures followed |
| **DR-09** | Recovery evidence is trustworthy and retrievable | Evidence store, checksums, auditing | Retrieval and integrity checks | Evidence can be audited/preserved |
| **DR-10** | Discrepancies and exceptions are fixed and retested | Finding register, changes, retests | Confirm post-fix state | Unclosed risks / verified remediations |

Each rule's conditions must specify scope, version, test cadence, thresholds, and owner. DR-03 cannot PASS without knowing which service RTO applies to or without a business-meaningful end milestone.

## 7. Recovery Evidence Collection Process

Design collection **before disaster strikes**; mid-incident, adding logs, permissions, or synchronized timestamps may be impossible.

### Steps

1. **Confirm claims/baseline:** retrieve approved BIA, recovery tier, RTO/RPO targets, and security baseline.
2. **Lock test scope:** services, dependencies, regions, data, release versions, and simulated conditions.
3. **Assign evaluators/approvers:** who executes, who verifies business functionality, and who independently reviews evidence.
4. **Establish milestones:** separate disruption, detection, declaration, decision, technical recovery, and business acceptance timestamps.
5. **Follow the runbook:** log tasks, non-sensitive inputs, owners, outcomes, and deviations.
6. **Collect raw evidence:** backup/restore records, event logs, metrics, security queries, sample transactions, checksums, change approvals.
7. **Reconcile:** verify data provenance, cross-source consistency, and limits from missing telemetry.
8. **Conclude:** PASS/FAIL/UNKNOWN/EXCEPTION per rule; do not collapse everything into one status.
9. **Remediate and retest:** open findings, fix, and capture fresh evidence before closing.
10. **Archive:** evidence index, access controls, checksums/integrity controls, retention, and retrieval capability.

### Evidence Lifecycle

```mermaid
flowchart LR
    A["BIA / DR plan / baseline"] --> B["Evidence plan and test scope"]
    B --> C["Recovery actions and timestamps"]
    C --> D["Raw evidence: logs, states, checks"]
    D --> E["Validation / correlation"]
    E --> F{"Meets criteria?"}
    F -->|Yes| G["Scoped PASS with evidence"]
    F -->|No| H["FAIL and finding"]
    F -->|Insufficient data| I["UNKNOWN / gather more evidence"]
    H --> J["Remediation and retest"]
    I --> J
    J --> D
    G --> K["Archive, review, and track expiry"]
```

Part of the evidence can be prepared during peacetime (inventories, policies, backup configs), while the rest emerges only during **test restores** or exercises. Both need clear versions and timestamps so assessors know which evidence remains valid.

## 8. Backup Evidence: What Is Needed and Its Limits

Backup evidence should include:

- **Policy:** which assets/data are protected, cadence, retention, locations, backup types, owners, and RPO targets.
- **Job history:** start/end times, statuses, sizes, alerts, retry errors, backup set IDs.
- **Scope:** databases/schemas/tables, volumes, object prefixes, app configs, secrets, certificates, and required metadata.
- **Storage protection:** encryption at rest/in transit, read/write/delete permissions, privilege separation, retention locks/immutability where applicable.
- **Off-site / fault-domain isolation:** can the same physical outage, logical deletion, or credential compromise impact backups?
- **Key availability:** are decryption/recovery keys preserved and validly retrievable when primary region is down?
- **Restore validation:** have checksums been verified, data read back, or systems restored into usable state?

### Three Conclusion Levels

| Evidence | Supportable Conclusion | Limitations |
|---|---|---|
| `backup_job.status=SUCCESS` | Tool reports job ran | Does not prove data can be restored |
| Backup ID present in separate vault with right permissions | Standby artifact exists in storage scope | Does not prove decryption, consistency, or app startup |
| Restore completed + integrity checks + business acceptance | Sample dataset restored and passed executed checks | Does not automatically prove all data, scenarios, or environments pass |

Test **actual recovery types**, not just listing backup files. Restoring a database from a full backup might succeed yet lack transaction logs required for RPO; a VM backup image might boot yet lack application keys/passwords.

### Protecting Against Ransomware and Sabotage

DR strategies may need offline, cross-account/cross-region, or immutable copies with appropriate bounds. Yet labels like "immutable," "air-gapped," or "cross-region" mean something only after identifying **who can delete/alter copies, admin access paths, key permissions, retention policies, and shared failure sources**.

When ransomware is suspected, recovery must assess **recovery point cleanliness**: the latest snapshot may already contain malware, compromised accounts, or malicious configs. "Recent snapshot" evidence never equals "safe snapshot."

## 9. Justified RTO Measurement

To measure RTO, define **start event** and **end event** grounded in business objectives. Reference milestones:

| Milestone | Example Meaning |
|---|---|
| `T_impact` | Service ceases meeting defined minimum conditions |
| `T_detect` | Monitoring or users detect the outage |
| `T_declare` | Incident Commander declares disaster/DR |
| `T_start_restore` | Restore/failover actions begin |
| `T_infra_ready` | VMs/clusters/networking technically ready |
| `T_app_ready` | Application startup and dependency checks pass |
| `T_business_accept` | Business owner confirms service meets acceptance criteria |

If the BIA measures from initial service loss to minimum acceptable business recovery, then:

\[
\text{Observed recovery duration} = T_{\text{business accept}} - T_{\text{impact}}.
\]

**Never arbitrarily start counting when the DR team clicks restore**, as doing so strips out detection, declaration, decision, and operator wait times; the resulting number hides real impact per BIA requirements.

### Illustrative Measurement Example

- Outage causes Payment API to fail acceptance criteria: **09:00 UTC**.
- Monitoring detects: **09:04 UTC**.
- DR plan activated: **09:10 UTC**.
- Recovery region infrastructure ready: **10:40 UTC**.
- Application passes functional and security checks; business owner accepts: **11:20 UTC**.

Actual recovery time per definition is **140 minutes**, since 11:20 minus 09:00 is 2 hours 20 minutes. Against an approved **120-minute** RTO, DR-03 = **FAIL** even though infrastructure ran at 10:40 and technical steps followed the runbook.

Also document clock quality across logging systems. If start times cannot be pinned down precisely, report confidence intervals or nearest justified milestones without fabricating false precision.

## 10. Measuring RPO Using Real Data

RPO concerns **acceptable data loss**, not simply backup frequency or instantaneous replication lag.

Suppose primary fails at 09:00 UTC. Evidence from transaction journals and the restored system shows:

- Transactions confirmed committed through **08:56 UTC** are present and verifiable on the restored system.
- Transactions committed after 08:56 before full halt **were not restored**, per reconciliation against trusted transaction sources.
- None of those transactions were **double-processed**; missing ones enter appropriate reconciliation workflows.

Time-based data loss in this example is roughly **4 minutes**, below a hypothetical **5-minute** RPO; DR-04 can PASS **for the proven dataset and scope**, provided commit/recovery sources are trustworthy and BIA definitions match.

### Cautions

1. **Latest backup time is insufficient:** a backup at 08:56 might miss earlier committed transactions if the mechanism is inconsistent.
2. **Verify the restored data's end timestamp:** rely on transaction log sequences, commit markers, checkpoints, or equivalent evidence—not file timestamps alone.
3. **Multiple data stores:** if DB meets RPO while queues, object storage, or stateful caches miss it, business functions can still lose data or double-process.
4. **Replication is not backup:** malicious deletions or encryption synchronize to replicas.
5. **Zero-data-loss claims need special evidence:** inspect all committed writes and transactional semantics rather than trusting a "synchronous replication" label.
6. **No source data to compare:** without determinable commit watermarks, conclude RPO as UNKNOWN or bounded rather than marking PASS just because the app runs.
7. **Recovering missing work:** replay or manual entry reduces business impact without erasing the fact that the initial recovery point lacked data; record pre- and post-reconciliation measurements separately.

### Cross-Component Linked Data

For example, orders are written to the database then pushed to a queue. Restoring only the DB to 08:56 while the queue holds events up to 08:59 causes workers to process messages lacking matching business records. Enforce a **recovery consistency protocol**: recovery ordering, offset checks, idempotency, deduplication, and reconciliation with authoritative sources.

## 11. Data Integrity, Consistency, and Application Verification

Technically successful restoration **does not prove data correctness**. Test across layers:

### Storage Layer

- Verify checksums/hashes of artifacts and restored data where formats/tools support it.
- Verify data is readable with valid keys and permissions.
- Check filesystem/volume health, object counts, or manifests within scope.

### Database Layer

- Verify schema/migration versions, metadata, transaction log state, and clean database open logs.
- Reconcile row counts, checksums/aggregates, referential integrity, and critical business tables.
- Verify roles/permissions, sensitive data, encryption, and audit logs.
- For distributed databases, confirm quorum/leader, consistency, and replication status match architecture.

### Application Layer

- Health checks traverse required dependencies rather than just returning HTTP 200 from a proxy.
- Controlled canary transactions verify read/write flows per requirements.
- Critical business paths: create requests, process, confirm, refund/reverse where applicable.
- Reconcile data across API, DB, queues, and third parties as needed.
- Verify authorization and auditing on sensitive actions.

### Sample Test Dataset Matrix

| Check Type | Input / Target | Acceptance Criteria |
|---|---|---|
| Structural | Schemas, indexes, sequences, versions | Compatible with restored application version |
| Referential | Orders–customers–line items | Zero orphan links beyond criteria |
| Financial reconciliation | Total transactions over period | Counts/totals match or exceptions classified |
| Event integrity | DB rows ↔ queue messages | Zero duplicates/losses beyond limits; uncertain outcomes handled |
| Functional | Canary transactions without real sensitive data | Succeed and generate proper audit events |
| Authorization negative test | Unauthorized principal attempts access | Request denied per policy |

**Matching row counts do not prove accurate data.** Two datasets can share identical counts yet differ in values, break relations, or miss committed transactions. Pick checks matching the business model and data criticality.

## 12. Post-Recovery Security Assurance

A recovery environment may temporarily differ from production: standby subnets, emergency roles, fresh certificates, backup keys, different images, or broader network rules. Thus, post-restore security checks are an **independent acceptance gate**, not a footnote to functional tests.

| Control | Post-Recovery Risk | Evidence to Inspect |
|---|---|---|
| **IAM / privileges** | Break-glass rights still active, over-broad service accounts | Effective IAM/RBAC state, access reviews, session logs |
| **Secrets / keys** | Invalid keys, leaked secrets, keys from old backups | KMS/secret configs, rotation/revocation history |
| **Network isolation** | DR environment exposes internet or unintended admin paths | Firewalls/security groups, routing, reachability tests |
| **Encryption** | Restored data unencrypted or TLS uses wrong certs | Encryption state, TLS configs and tests |
| **Auditing / monitoring** | Recovery actions unlogged, detections disabled | Audit configs, source-to-sink canaries, alert delivery |
| **Patch / config baseline** | Restoring old OS images with CVEs or outdated hardening | OS/runtime versions, vulnerability scans, baseline diffs |
| **Supply chain integrity** | Restored artifacts mismatch digests or lack provenance | Approved release digests, signature/provenance checks |
| **Backup protection** | Copies made public or delete rights broadened post-recovery | Storage permissions, retention/immutability settings |
| **Isolation from compromise** | Restoring malware, persistence, or compromised credentials | Appropriate threat hunting/forensics, clean restore-point decision |
| **Logging and evidence** | Records cannot prove operator actions | Privileged activity logs, timelines, change approvals |

When recovering from a compromise incident, **distinguish technical restoration from safety sign-off to open service**. A snapshot may run yet contain malicious accounts; restoring into a clean room to scan/investigate may be necessary before taking production traffic.

Never permanently disable MFA, network segmentation, auditing, or TLS to hit RTO. If an emergency exception is genuinely approved, bound it by asset, duration, risk owner, compensating controls, and revocation check. Running under an exception does not mean all security rules PASS.

## 13. Failover, Failback, and Anti-Split-Brain Evidence

**Failover** moves services from the affected environment to standby. **Failback** returns services to primary or another target once ready. Both carry distinct risks and need dedicated testing.

### What Failover Must Prove

1. Activation criteria and approvers match the runbook.
2. Primary is properly **fenced/quiesced**, stopping conflicting writes.
3. Standby data reaches a verifiable recovery point.
4. Service discovery, DNS/load balancers, networking, certificates, and identities shift properly.
5. Application functional checks and security baselines are confirmed.
6. Monitoring and alerting work in the standby region.
7. Zero unauthorized dual active writers or duplicate transaction processing.

### What Failback Must Prove

- Primary root cause is resolved with an approved resync plan.
- Data from standby returns or reconciles without overwriting new transactions.
- Clear freeze/ownership handoff milestone between both writers.
- Network flows and admin privileges revert to expected baselines.
- Read/write, business, audit, and backup checks at primary pass.
- Unneeded emergency exceptions, temporary credentials, temporary routes, and DR resources are reviewed/revoked.

**"DNS points correctly" is insufficient.** DNS has TTLs, client caches, and long-lived service connections; traffic or jobs may still write to the old primary. Evidence must cover writer ownership, fencing, transaction sequences, and architectural split-brain analysis.

### Failover/Failback Test Matrix

| Scenario | Test | Expected Result |
|---|---|---|
| Primary fails and stops responding | Triggered failover | Only one environment writes data per policy |
| Primary partially recovers | Attempt to block unauthorized old writer | Fencing verified |
| DNS switched while clients hold old connections | Inspect traffic and sessions | No writes land at wrong target |
| Logs/queues lag during switchover | Reconciliation and offset checks | No loss/duplicates beyond thresholds |
| Failback with new data at DR | Resync and controlled cutover | New data preserved, single writer |
| Missing permissions/keys in standby | Dependency and security tests | Reports FAIL/UNKNOWN; never declares recovered |

Actions affecting production data need safe test procedures and approvals; use simulated environments or bounded fault injection to verify each risk without harming customers.

## 14. Read-Only Evidence Collection Practices

During tests or incidents, prefer **non-mutating observations** to avoid disrupting investigations. Commands below are examples only; access rights, environments, and data availability vary by system.

### Kubernetes: Verifying Application Resources in Recovery Environment

```bash
# Ensure reading the right cluster context; never rely on defaults.
kubectl config current-context

# Inspect nodes, workloads, and services in namespace.
kubectl get nodes -o wide
kubectl get deployments -n payments -o wide
kubectl get pods -n payments -o wide
kubectl get services -n payments -o wide

# Confirm rollout state and current configuration.
kubectl rollout status deployment/payment-api -n payments --timeout=30s
kubectl get deployment payment-api -n payments -o yaml
```

`kubectl rollout status` observes rollout conditions and waits briefly; it does **not** confirm transaction integrity, RPO, business checks, or enforced network policies. `Available=True` is only partial evidence.

### Database: Illustrative Safe Read Checks

Assuming PostgreSQL, run only with an **approved SELECT-only account** on test/DR systems:

```sql
-- Check current server recovery mode.
SELECT pg_is_in_recovery() AS is_standby;

-- Server version needed to verify recovery plan alignment.
SHOW server_version;

-- Status and record counts in a sample business table.
SELECT status, COUNT(*) AS records
FROM public.orders
GROUP BY status
ORDER BY status;
```

On standbys, functions can report replay times or LSN positions; however, **a single replay timestamp cannot prove RPO** without commit data and reliable reconciliation. The SQL sample assumes `public.orders` exists and does not apply verbatim across all databases or schemas. On large tables, even full count queries carry cost; select methods suited to non-disruptive operation.

### Other Evidence Sources

- Backup/restore task IDs and system job logs.
- Artifact checksums and repository retention reports.
- Cloud management/audit events for resource creation, networking, IAM, and key access.
- Canary transaction results marked as test, avoiding real customer data.
- Approval tickets, IaC/release changes, decision logs, and runbook execution logs.
- Results from retrieving evidence back out of independent storage.

**Never gather evidence by screenshotting or exporting raw secrets.** Use references, checksums, config states, audit events, and sanitized sample data instead.

## 15. Designing a Recovery Evidence Plan Pre-Incident

A **Recovery Evidence Plan** defines upfront which evidence must appear in every exercise or recovery. Below is **organization-defined conceptual YAML**, not a live Kubernetes resource or provider config:

```yaml
recoveryEvidencePlan:
  id: DR-EVIDENCE-PAYMENTS-PROD
  version: "1.0.0"
  state: approved
  service: payment-api
  environment: production
  owners:
    recovery: Platform DR
    businessAcceptance: Payment Operations
    securityAssurance: Security Assurance
  objectives:
    rtoMinutes: 120
    rpoMinutes: 5
    recoveryLevel: "payment-and-status-query-available"
  scope:
    components:
      - payment-api
      - payment-database
      - payment-queue
      - iam-and-kms-dependencies
      - audit-log-pipeline
    recoveryScenario: primary-region-unavailable
  requiredChecks:
    - id: DR-02
      description: restore-readable
      requiredEvidence: [restore-job, checksum-and-read-check]
    - id: DR-03
      description: business-rto
      requiredEvidence: [impact-time, business-acceptance-time]
    - id: DR-04
      description: data-rpo
      requiredEvidence: [commit-watermark, recovered-watermark, reconciliation]
    - id: DR-05
      description: data-and-functional-consistency
      requiredEvidence: [transaction-tests, db-queue-reconciliation]
    - id: DR-06
      description: post-recovery-security-baseline
      requiredEvidence: [iam-review, tls-check, audit-canary]
    - id: DR-07
      description: failover-no-split-brain
      requiredEvidence: [fencing-state, writer-ownership, route-check]
  onMissingEvidence: UNKNOWN
  evidenceRetention: "according-to-approved-retention-policy"
  sourceRevision: "<approved-git-revision>"
```

Keys such as `recoveryLevel`, `requiredEvidence`, and `onMissingEvidence` are **educational conventions** requiring real evaluators and measurement definitions to run. Naming evidence does not mean evidence was generated. For multi-datastore apps, test plans must list each data source individually rather than a single generic `data-rpo` field.

## 16. Sample Evidence Record for a Recovery Run

A record should let assessors reconstruct **test conditions, timestamps, per-control results, conclusion bounds, and open findings**.

```json
{
  "recoveryRunId": "DR-DEMO-20261128-01",
  "exerciseOrIncident": "controlled-failover-test",
  "incidentId": "INC-DEMO-058",
  "service": "payment-api",
  "scope": ["production-simulated/region-a", "dr-lab/region-b"],
  "baselineId": "DR-EVIDENCE-PAYMENTS-PROD",
  "baselineVersion": "1.0.0",
  "startedAt": "2026-11-28T09:00:00Z",
  "detectedAt": "2026-11-28T09:04:00Z",
  "declaredAt": "2026-11-28T09:10:00Z",
  "infrastructureReadyAt": "2026-11-28T10:40:00Z",
  "businessAcceptedAt": "2026-11-28T11:20:00Z",
  "observedRtoMinutes": 140,
  "rtoTargetMinutes": 120,
  "observedDataLossMinutes": 4,
  "rpoTargetMinutes": 5,
  "results": {
    "DR-02": "PASS",
    "DR-03": "FAIL",
    "DR-04": "PASS",
    "DR-05": "PASS",
    "DR-06": "PASS",
    "DR-07": "PASS"
  },
  "evidenceRefs": {
    "restoreJob": "evidence://dr-demo/restore-job",
    "rtoTimeline": "evidence://dr-demo/timeline",
    "dataWatermarks": "evidence://dr-demo/reconciliation",
    "securityCheck": "evidence://dr-demo/security",
    "businessAcceptance": "evidence://dr-demo/acceptance"
  },
  "findings": ["DR-FIND-021"],
  "review": {
    "assessor": "Security Assurance",
    "acceptedBy": "Payment Operations",
    "retestRequired": true
  }
}
```

**This is hypothetical data** for instructional use. `scope` carries a simulation label, so this result cannot be used to claim live production recovered in 140 minutes. Exercise RTOs must be interpreted by **assumptions, scale, and similarity to production**; real recovery evidence carries different bounds.

Operational records should retain underlying facts rather than summary numbers alone: event IDs, actual commit/recovered watermarks, clock sources, approvers, snapshot IDs, checksums, tool versions, environments, scripts, queries, logs, and decision timelines.

## 17. Evidence Trustworthiness, Integrity, and Chain of Custody

Recovery evidence can support internal reviews, independent audits, security investigations, and when needed, legal demands. Therefore, govern provenance and retrieval rights.

### 17.1. Provenance and Timing

- Every artifact records **source system**, collector, actor/role, creation time, collection time, and version.
- Use timezone-aware timestamps, preferring UTC when aggregating; note clock skew and late-arriving events.
- Tag with **recovery run ID / incident ID** so separate runs never mix.
- Maintain links from summary results to **raw evidence** with proper access controls.
- Claims of "recovered" must cite exact functional and security checkpoints, not just VM boot times.

### 17.2. Integrity and Chain of Custody

To protect artifact integrity, use checksums, digital signatures, write-once/retention locks, or evidence-vault audit trails commensurate with risk. Yet **a matching hash only proves the compared bytes did not change per that method; it does not prove original data was accurate or trustworthy**.

Chain of custody logs who collected what, when, to whom it transferred, how originals and copies were handled, and under what storage controls. Use controlled copies when extracting for reports; avoid altering raw artifacts in ways that lose provenance.

### 17.3. Confidentiality and Retention

Backup and restore logs can contain usernames, file paths, internal addresses, SQL, tokens, sensitive data, or metadata valuable to attackers. Require:

- Separating management/audit summaries from raw forensic artifacts.
- Restricting access by group; logging evidence reads, edits, and deletions.
- Scrubbing secrets/tokens and unnecessary personal data prior to sharing.
- Applying retention per laws, contracts, data classifications, audit obligations, and legal holds where applicable.
- Periodically testing evidence retrieval and confirming valid read permissions.

Rules like "keep evidence 7 years" or "all records immutable" cannot be set without checking actual policies and obligations; nor should sensitive data be kept indefinitely just for audit convenience.

## 18. Evaluating PASS / FAIL / UNKNOWN / EXCEPTION

A DR dashboard must separate **control outcomes** from **evidence completeness**.

| Status | Usage Condition | Example |
|---|---|---|
| **PASS** | Rule applies; sufficient, fresh evidence proves target met | RTO measured at business milestone ≤ threshold; sign-off present |
| **FAIL** | Evidence confirms a mandatory requirement was unmet | Restore exceeded RTO, failed to recover data within RPO, auditing broken |
| **UNKNOWN** | Insufficient sources/permissions, lost timeline, or unmeasurable | Actual recovered transaction watermark unknown |
| **EXCEPTION** | Deviation accepted by risk owner with scope, expiration, and compensating controls | Temporary DR operation permitted with restricted control, approved |
| **NOT_APPLICABLE** | Rule does not apply per approved baseline and scope | Failback test N/A for system designed never to return to old primary |

**UNKNOWN never counts as PASS. EXCEPTION never turns a gap into PASS.** For instance, if a test skipped failback, it cannot pass failback; mark `NOT_TESTED/UNKNOWN` per internal convention or N/A if the baseline validly excludes failback.

### Distinguishing Three Conclusion Statements

- **"We have backups"**: based on artifact/policy presence.
- **"We can restore"**: based on successful restore tests under defined scope and conditions.
- **"We can safely recover operations per objectives"**: additionally requires RTO/RPO, business acceptance, data consistency, security controls, dependencies, and authorized sign-off.

Broader claims require broader evidence sources and checks.

## 19. Designing Verifiable Disaster Recovery Exercises

A test plan stating only "region switchover succeeded" is inadequate. Design a **scenario matrix**:

| Test ID | Scenario | What Must Be Proven |
|---|---|---|
| DR-T01 | Restore a dataset from selected backup | Readable, checksum and logical integrity pass |
| DR-T02 | Restore into isolated environment | Keys/permissions work without impacting production |
| DR-T03 | Full primary region loss | Execute DR across full dependency graph |
| DR-T04 | Latest backup corrupted or suspected maliciously encrypted | Pick cleaner recovery point and assess RPO/impact |
| DR-T05 | Primary KMS/IdP unavailable | Secure recovery access without dropping auditing |
| DR-T06 | Failover while old system retains a writer | Fencing/no-split-brain proven |
| DR-T07 | Database and queue at different recovery points | Reconciliation avoids business loss/duplication beyond limits |
| DR-T08 | Audit logging not running in DR region | Security gate blocks opening production or valid exception exists |
| DR-T09 | Key staff absent, shift handoff | Runbook, approvers, and backup contacts work |
| DR-T10 | Failback after DR generated new data | Data preserved; sync and ownership verified |
| DR-T11 | Test evidence unretrievable | UNKNOWN or FAIL evidence rule per baseline |
| DR-T12 | Outage extends past RTO | Escalation, communications, and fallbacks trigger per policy |

Exercises may combine tabletops, walkthroughs, component restores, integration tests, partial failovers, and full-scope DR drills. **Tabletops do not replace live restores**; testing one table does not equal verifying an entire service. When full production drills are too risky, record which parts were proven by simulation, which in live environments, and residual risks.

### Before – During – After a Test

**Before test:** approve scope, rollback plan, non-sensitive dataset, test assets, monitoring, accountable roles, exit criteria, and evidence preservation rules.

**During test:** log timestamps, actions, approvals, authorized commands, outcomes, deviations, and anomalies. Never quietly adjust baseline criteria mid-test.

**After test:** compare against RTO/RPO, security baseline, and business acceptance; publish FAIL/UNKNOWN and exceptions; open remediation tasks, retest; archive evidence and update runbooks.

## 20. Illustrative Real-World Scenario: Recovering Payment API to Standby Region

### Context

An e-commerce company operates Payment API, database, queues, secret manager, and cloud infrastructure. Hypothetical BIA targets **120-minute RTO, 5-minute RPO**. The primary region fails at 09:00 UTC. The DR runbook uses backups/replication to the standby region and requires validating functions, data, and security controls before opening service.

### Timeline and Evidence

| UTC (Hypothetical) | Activity | Evidence |
|---|---|---|
| 09:00 | Loss of payment processing per BIA conditions | Service health/transaction failures, impact timestamp |
| 09:04 | Monitoring detects; SOC/On-call receives alert | Alert ID, delivery/ack |
| 09:10 | Incident Commander approves DR | Decision log, runbook version |
| 09:20 | Restore begins in standby region | Restore job IDs and backup selection rationale |
| 10:10 | Data and queues ready for consistency checks | Restore results, commit/queue watermarks |
| 10:40 | Networking, compute, and endpoints ready | IaC/deploy logs, DNS/routing, health checks |
| 11:00 | Functional tests pass, yet DR audit sink missed canary | Transaction test; audit test FAIL |
| 11:15 | Fix audit pipeline config; retest canary to protected sink | Policy diff, event ID, receipt |
| 11:20 | Security and business acceptance finish; traffic shifts | Acceptance approval and operational checks |
| Afterward | Evaluate failback and pending data | Reconciliation and follow-up decisions |

### Per-Rule Conclusions

- **DR-02 / Restore:** PASS for tested datasets if backup/restore jobs, checksums, and data read results exist.
- **DR-03 / RTO:** FAIL because 09:00 to 11:20 is **140 minutes**, exceeding 120-minute RTO.
- **DR-04 / RPO:** Can PASS if transaction evidence proves recovery point 08:56 and all writes between 08:56 and 09:00 are accounted for, implying ~4 minutes lost against a 5-minute target. Without source commit data, mark UNKNOWN.
- **DR-05 / Consistency:** PASS when DB, queues, and business logic reconcile within approved scope.
- **DR-06 / Security:** FAIL at 11:00 because the log sink dropped auditing; after the 11:15 fix and full verification, re-evaluate per criteria.
- **Business acceptance:** completed at 11:20; never use 10:40 "infra ready" as RTO completion.

### Lessons

Recovery can **succeed technically yet fail RTO commitments**. Enforcing the security gate prevented opening service without auditing, though it added recovery time—a trade-off fixed by improving runbooks and DR configs ahead of time, not by dropping safety checks.

File findings for the unconfigured DR audit pipeline and bottlenecks causing RTO breach. On retest, measure end-to-end duration rather than just the time to fix one component.

## 21. Finding Remediation and Retest Process

Recovery evidence turns DR weaknesses into **work items with owners, priorities, and closure criteria**.

1. **Log finding per rule:** DR-03 RTO breach, DR-06 audit pipeline FAIL, DR-04 missing data watermark, etc.
2. **Verify evidence:** timestamp sources, clock sync, versions, data scope, telemetry gaps, test vs. production distinction.
3. **Prioritize by risk:** critical services and data, duration of lost visibility, financial impact, compliance requirements.
4. **Identify causes:** IdP/KMS dependencies, manual steps, slow backup vaults, DNS, data replay, keys/permissions, missing comms.
5. **Select remediation:** increase automation, change backup strategy, update baselines, improve failover/fencing, privilege controls, log pipelines.
6. **Approve changes:** record risk, impact, and rollback when updating DR infrastructure.
7. **Controlled retest:** test the exact failed conditions without breaking previously passing functions.
8. **Close with evidence:** retain before/after states, test IDs, outcomes, and verifier sign-off.
9. **Manage remaining exceptions:** specify scope, duration, risk owner, and compensating controls.

**Never close a finding just because a ticket says "done" or a PR merged.** If DR configs changed without running corresponding verification, assurance status must still indicate unverified conditions.

## 22. Recovery Assurance KPIs and Dashboards

| Metric | Suggested Definition | Limitations to Disclose |
|---|---|---|
| **Recovery test coverage** | Share of required services/scenarios with valid tests in period | Testing one component is not full-service testing |
| **Verified restore success** | Share of restores passing integrity/functional checks | Backup job success is a separate metric |
| **RTO attainment** | Share of tests with observed duration ≤ objective | Meaningful only with consistent start/end milestones |
| **RPO attainment** | Share of recovery datasets with evidence proving loss window ≤ objective | Missing watermarks must remain UNKNOWN |
| **Evidence completeness** | Share of asset–rule pairs holding all mandatory evidence sources | Never fold unobserved assets into PASS |
| **Security gate compliance** | Share of recoveries passing security checks pre-launch | Display exceptions separately |
| **Failover/failback validation** | Share of scenarios proving ownership/fencing/reconciliation | Avoid counting failover as covering failback |
| **Time to verified remediation** | Finding to evidenced passing retest | Distinct from ticket closure time |
| **Recovery evidence freshness** | Age of latest valid test | Architecture changes can invalidate recent evidence |
| **Exception aging** | Count and age of open/expired exceptions | Never mix exceptions into compliance rates |
| **Recovery backlog** | Records/transactions awaiting reconciliation post-recovery | Service up does not mean backlog = 0 |

### Designing Meaningful Dashboards

Break down views by **service tier, failure domain, scenario, baseline version, and environment**. A roll-up saying "95% DR readiness" hides danger if the untested 5% is the critical payment platform. Missing data must show UNKNOWN, an owner, and a collection plan.

Distinguish **time-based freshness** from **change-based freshness**. A restore test from three months ago may still apply if architecture stayed stable; yesterday's test may already be stale if this morning changed KMS, database engines, or queue topology. Policies must define which changes mandate retesting.

## 23. Common Mistakes

1. **Equating backup success with recovery success:** skipping restores, decryption, and data verification.
2. **Starting RTO at the restore click:** omitting detection, declaration, and decision times.
3. **Treating "latest backup" as RPO:** failing to verify commit watermarks and actual restored data.
4. **Inconsistent business milestones:** marking recovered when apps boot while transactions fail.
5. **Testing a single server alone:** ignoring IdP, networking, secrets, queues, databases, and partners.
6. **Restoring compromised snapshots:** lacking clean-point evaluation and persistence checks.
7. **Bypassing DR security:** widening firewalls, turning off MFA/TLS or auditing to save time.
8. **Conflating failover with failback:** returning primary causes split-brain and lost DR writes.
9. **Not reconciling multi-store data:** DB, queues, and object storage sit at mismatched points.
10. **Using screenshots as sole evidence:** lacking timestamps, sources, queries, and versions.
11. **Unable to retrieve old evidence:** reports exist while raw logs expired or lack read rights.
12. **Forgetting clock skew impacts:** seemingly precise RTO/RPO built on untrusted source clocks.
13. **Counting UNKNOWN as PASS:** missing evidence produces fake compliance scores.
14. **Confusing staging tests with production guarantees:** data, load, privileges, and topologies differ.
15. **Closing findings on config edits:** skipping retests and business acceptance.
16. **Leaving emergency privileges post-recovery:** break-glass sessions/credentials linger.
17. **Wiping incident traces during DR cleanup:** losing operational and decision evidence.
18. **Unversioned BIA/DR plans:** assessors compare against shifting or unapproved targets.
19. **Skipping independent backup integrity checks:** results from the same system share common-mode errors.
20. **Claiming "fully recovered" while backlogs/exceptions remain:** misrepresents business state.

## 24. Self-Assessment Questions and Exercises

1. A backup job reports SUCCESS daily, yet no restore test ran in 12 months. What can be concluded? What must be added to satisfy DR-02?
2. A system stopped responding at 08:00, DR was declared at 08:25, VMs booted at 09:10, and business service was accepted at 10:30. Calculate recovery time if RTO starts at disruption, and explain why VM boot time is not the end milestone.
3. RTO is 90 minutes; two people measured differently because one started at incident declaration. Which method and evidence resolve this?
4. The latest backup says 08:55, outage hit at 09:00, and RPO is 10 minutes. Why can PASS not yet be recorded? Which commit/replay watermarks and reconciliation checks are needed?
5. Database restores completely yet queues hold duplicate events, sending two confirmation emails per order. Classify the issue and propose security/consistency checks.
6. Regional failover succeeds functionally yet the audit sink fails. How should DR-06 and "service recovered" be concluded?
7. During a DR drill, emergency credentials were used and left unrevoked after closing the incident. Which evidence checks this and what is the conclusion?
8. A backup has a valid checksum yet was taken after the database was illicitly modified. Can it be declared safe? Why or why not?
9. Build a DR-01 through DR-10 matrix for a service with API, PostgreSQL, queues, storage, KMS, and cloud IAM; specify evidence sources per rule.
10. A DR region processed transactions for four hours before primary returned. Design failback conditions preventing loss of new writes.
11. A DR report PASSES every rule except DR-04 UNKNOWN because source journals were unreadable. Can you report "full DR passed"? Write a scoped conclusion.
12. Evidence documents include tokens and customer names for auditor lookup. Propose how to reduce sensitivity while preserving traceability.
13. Yesterday's test ran on a small DB; production holds 10 TB with totally different workloads. State extrapolation limits and next tests.
14. In the Payment API case study, calculate actual RTO and evaluate the 120-minute target; with a 5-minute RPO and verified 08:56 recovery point, what extra conditions must be checked?
15. A team fixed an audit policy in DR but checked only Git. What source-to-sink tests are needed to close the finding?
16. Define evidence preservation steps during ransomware when attackers may alter backups and logs.
17. Draft PASS/FAIL/UNKNOWN criteria for the claim "order data and payment events are consistent post-recovery."
18. Plan a coordinated exercise across security, platform, DBA, application, and business owners; list checkpoints, artifacts, and approvals.

**Good answer criteria:** link **BIA objectives → assets/dependencies → recovery controls → real tests → measurement milestones & raw data → security/functional acceptance → scoped conclusions → remediation & retest**. Where data is missing, explicitly state what remains unproven rather than assuming positive outcomes.

## 25. References

- **NIST SP 800-34 Rev. 1 – Contingency Planning Guide for Federal Information Systems:** BIA, recovery strategies, plan testing, training, maintenance, and contingency evidence.
- **NIST SP 800-53**, especially **CP** (Contingency Planning) family alongside **AU**, **AC**, **SI**, **CM**, **SC**, and **IR**: reference for controls, logging, configuration changes, and recovery safeguards.
- **ISO 22301 – Security and resilience — Business continuity management systems:** organizational framework and continuous improvement of business continuity.
- **ISO/IEC 27031 – ICT readiness for business continuity:** connecting ICT readiness to business continuity requirements.
- **NIST Cybersecurity Framework (CSF) 2.0:** placing recovery within risk governance, protection, detection, response, and recovery.
- **NIST SP 800-61**, relevant incident response guidance: handling, coordination, evidence preservation, and post-incident verification.
- **Version-specific database/storage/cloud provider documentation** on backup, restore, replication, retention, key management, auditing, and disaster recovery: vital sources for exact tool semantics and recovery limits.
- **Internal BIA, DR plans, security baselines, data classifications, runbooks, and contracts:** authoritative basis for system-specific objectives, scope, and acceptance conditions.

**Recovery evidence** has value when it proves a reconstructible chain of facts: **what recovered, using what data, in how long, with how much data loss, whether security held, and who verified the results**. A credible disaster recovery assurance program never hides FAIL/UNKNOWN; it uses those findings to prioritize fixes, retest, and continuously raise recoverability.
