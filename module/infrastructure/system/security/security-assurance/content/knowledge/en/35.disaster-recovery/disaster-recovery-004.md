# Restore Test

A multi-tenant SaaS platform running in the cloud backs up its database hourly, enables object storage versioning, and replicates copies to another region. The dashboard consistently shows "backup succeeded." During an exercise, the operations team must rebuild the system in the recovery region assuming loss of the primary region. The database restores, but the application cannot read data because the KMS key in the old region is unreachable; a service account in the recovery region lacks permissions; queue replay sends duplicate notification emails; and the latest backup had never been tested to verify which tenants' data was actually retrievable. The outcome: **backups existed, yet safe recoverability was unproven**.

A **Restore test** is the activity of **performing a controlled restoration of systems, data, or configurations from designated backup copies/recovery media**, then **verifying the completeness, correctness, availability, and security of the restored state**, measuring recovery objectives, and recording evidence for a scoped decision.

In the **Disaster recovery** chapter of the **SECURITY_SECURITY_ASSURANCE** module, a Restore test is not merely restarting servers. It supports building an evidence-based assessment that systems meet security objectives—from risks, requirements, and security controls to testing, auditing, and finding remediation. The assurance chain is **business impact/risk → recovery requirements → backup/DR controls → restore procedure → controlled test → integrity/security verification → evidence → remediation/risk decision → re-test and monitoring**.

This lesson explains how to design, execute, measure, and evaluate Restore tests for applications, databases, storage, cloud, Kubernetes, and multi-tenant SaaS systems. All system names, timestamps, figures, and commands are **hypothetical examples**, not test results from a live environment.

## 1. Why Having Backups Does Not Mean You Can Restore

A system can produce backup files successfully yet still fail to restore a service because:

- Copies are corrupted, missing necessary files/logs, or have never been read back.
- Restore tools are incompatible with the database version, schema, or runtime.
- Backups are encrypted, but decryption keys, KMS permissions, or recovery credentials are missing.
- Data exists without the IaC, cluster configs, DNS, routing, IAM, certificates, and secrets needed to run the app.
- Backups reside within the same trust boundary as a compromised account, vulnerable to deletion/modification alongside production.
- Data across database, object storage, queues, and caches is inconsistent at the recovery point.
- A past restore ran in a lab without evidence of environment, scope, or data correctness.
- Recovery depends on a single person, tool, or vendor no longer available.
- The application runs, but security controls in the new environment fail to meet baseline.
- Copies contain malware/persistence or pre-existing bad state; restoring reintroduces the threat.

Thus, **backup job status** is only a signal about copy creation, whereas a **Restore test** is the verification that those copies can restore committed capabilities.

### 1.1. Concepts to Distinguish

| Concept | Meaning | What It Does Not Yet Prove |
| --- | --- | --- |
| **Backup** | Creating data/config copies for recovery | Copies are readable, have all dependencies, or are safe |
| **Backup verification** | Checking manifests, hashes, checksums, or copy format | Applications run properly after restore |
| **Restore** | Loading data/state from copies into a target | Business and security requirements are satisfied |
| **Restore test** | Executing and verifying planned recovery in an authorized environment | Every disaster scenario will succeed |
| **Failover test** | Shifting traffic/workloads to a standby system | Historical backups can be restored |
| **Disaster recovery exercise** | Practicing multiple components, people, and procedures during a disaster | All controls are assessed if the drill scope is narrow |
| **Cyber recovery test** | Verifying recovery from compromise/ransomware and selecting trusted recovery points | Every trace of persistence has been removed |
| **Business continuity test** | Confirming essential business operations continue or recover | All digital data has been restored intact |

Restore tests can be part of a DR exercise or cyber recovery, but they should not be conflated. For instance, testing a database restore in staging differs from exercising **total loss of the management cloud account**.

### 1.2. At What Level Can You Restore?

Tests can target:
- **Object/file level:** a single file, object version, certificate, or artifact.
- **Database level:** schemas, datasets, instances, transaction logs, and point-in-time recovery.
- **Application/service level:** database + queue + worker + API + configs.
- **Infrastructure/platform level:** clusters, IAM, networking, storage, secrets, and workloads.
- **Region/site level:** recovery in an alternate region/location.
- **Business capability level:** end-to-end business flows, e.g., creating and downloading documents for the right tenant.
- **Clean/cyber recovery level:** recovering from a pre-compromise point and re-verifying system trustworthiness.

A passing file-level test is **not** sufficient evidence for claiming "the entire platform recovers within committed duration."

## 2. Defining Recovery Objectives Before Designing Tests

A Restore test is meaningful only when **"success" is clearly defined**. These objectives typically originate from Business Impact Analysis (BIA), data/asset classification, threat models, and business owner requirements.

### 2.1. RPO — Recovery Point Objective

**RPO** is the maximum acceptable data loss, usually expressed as the **time interval** between the disruption/incident milestone and the committed data recovery point.

For example, the business accepts a **15-minute** RPO. If an incident occurs at 14:00 UTC and verifiable restored data reaches 13:47 UTC, the gap is **13 minutes**, meeting RPO in this **sample scenario**. However, if a backup file bears timestamp 13:47 without proving transactions committed up to that time are present, that is insufficient to conclude actual data loss is 13 minutes.

**Do not infer the consistent committed data timestamp from backup completion time.** For snapshots and database logs, understand backup semantics, transaction boundaries, replication lag, log archiving, and specific recoverable points.

### 2.2. RTO — Recovery Time Objective

**RTO** is the target duration to restore a service or business capability after a disruption as defined and agreed.

For example, a **60-minute** RTO. If disruption begins at 14:00 and by 14:55 UTC the service is restored with **all mandatory conditions met**, measured duration is **55 minutes**, meeting the illustrative objective. However, if only the API health check turns green at 14:40 while token validation, data writes, and security logging remain broken until 15:10, **safe** recovery time must not be reported as 40 minutes.

Specify **start point** and **end point** for RTO measurement in the plan, aligned with business commitments. Some teams measure from incident declaration; if rules exclude detection delay, the report must state that limitation rather than implicitly claiming full outage duration was measured.

### 2.3. RPO/RTO Are Not Guaranteed by Backup Frequency

| Configuration or Result | Supportable Conclusion | Unsupportable Conclusion |
| --- | --- | --- |
| Backups every 15 minutes | System attempts to create recovery points frequently | Guaranteed 15-minute RPO |
| Snapshot succeeded | Copy created per snapshot mechanism | Multi-system data is consistent |
| Database restore took 10 minutes | Database recovered in that test | System-wide business RTO is 10 minutes |
| DR region passes health check | Partial service readiness | Business, IAM, audit, privacy are all correct |
| Immutable backups exist | May strengthen anti-delete/anti-tamper protection | Backups are definitely clean prior to compromise |
| Staging test PASSES | Controls worked within tested staging scope | Production and DR are fully compliant |

### 2.4. Additional Objectives to Include

Depending on risk, define:

- **Data integrity:** restored data must be consistent and free from unintended modification.
- **Confidentiality:** sensitive data is not exposed to unauthorized environments/privileges.
- **Authentication/authorization:** principals, roles, tenant isolation, and secrets are verified.
- **Observability:** audit events, logs, metrics, and alerts operate after restore.
- **Functional correctness:** critical business transactions execute properly.
- **Recoverability of dependencies:** KMS, IdP, DNS, messaging, storage, APIs.
- **Incident-safe recovery:** do not restore persistence, compromised secrets, or unaddressed attack paths.
- **Operability:** runbooks and on-call permissions suffice without relying on a single individual.
- **Evidence quality:** scope, timestamps, artifacts/configs, and results are independently verifiable.

## 3. Selecting Scope and Restore Test Scenarios

No single "restore everything" test represents all threats. Build a catalog organized by **failure scenarios** and criticality.

### 3.1. Illustrative Scenario Matrix

| Scenario ID | Simulated Incident | Restore Target | Criteria to Observe |
| --- | --- | --- | --- |
| `DR-T01` | Accidental deletion of an object | Specific object version | Content and metadata accurate, permissions not broadened |
| `DR-T02` | Operational error on database | PITR to pre-error point | Transaction consistency and RPO |
| `DR-T03` | Database instance failure | Restore instance + schema + roles | Application flows operate |
| `DR-T04` | Node/cluster loss | Rebuild platform + persistent data | Deployment, network, IAM, and runtime controls |
| `DR-T05` | Primary region loss | Cross-region recovery | RTO/RPO, DNS, KMS, traffic cutover |
| `DR-T06` | Primary backups deleted | Use immutable/offsite copy | Independence and ability to decrypt |
| `DR-T07` | Compromise/ransomware | Clean recovery point and hardened environment | Does not reintroduce known compromised state |
| `DR-T08` | KMS/key permission failure | Recover privileges/keys within authorized scope | Backup decryptable, full auditing |
| `DR-T09` | Queue has pending jobs | Restore/reconcile messaging state | No duplicate side effects |
| `DR-T10` | Tenant requests partial recovery | Tenant-scoped recovery | No impact on other tenants |
| `DR-T11` | Latest backup is corrupted | Select alternate recovery point | State actual RPO and escalation |
| `DR-T12` | Backup job PASSES but object store lacks copies | Restore related data | Coverage gap detected |

One test may cover multiple scenarios if clearly described in the plan. Never bundle a file restore PASS into a ransomware recovery PASS without testing clean-point selection and identity resets.

### 3.2. Prioritizing Scenarios

Factors:
1. Impact on confidentiality, integrity, availability.
2. Critical business capabilities and data classification.
3. Single points of failure and blast radius.
4. Likelihood of needing recovery under compromise.
5. Extent of recent changes to backup/DR architecture.
6. Confidence in previous restore evidence.
7. Completion duration and cross-system dependencies.
8. Applicable contractual, regulatory, and data residency obligations.
9. Test cost/risk and feasibility of setting up an isolated environment.
10. Open findings or nearly expired exceptions.

**Do not pick only easy-to-pass scenarios.** Tests must match real risks with controlled impact.

## 4. Dependency Model of a Restorable System

Application recovery is not just data recovery. Missing one dependency can keep a service from reaching a secure state.

```mermaid
flowchart LR
    B[("Backup / immutable copies")] --> REST["Restore engine + runbook"]
    KMS["Keys / trust roots / credentials"] --> REST
    IAC["IaC + images + config versions"] --> REST
    REST --> DB[("Database / PITR")]
    REST --> OBJ[("Objects / files")]
    REST --> APP["Application / API"]
    DB --> APP
    OBJ --> APP
    IDP["IAM / IdP / workload identities"] --> APP
    DNS["DNS / network / TLS"] --> APP
    APP --> Q["Queues / workers"]
    APP --> VERIFY["Functional + security validation"]
    Q --> VERIFY
    LOG["Audit / detection / monitoring"] --> VERIFY
    VERIFY --> DEC["Recovery decision + evidence"]
```

### 4.1. Dependency Inventory

| Dependency | Required Evidence | Typical Failure Mode |
| --- | --- | --- |
| Backup repository | Inventory, location, retention, access, checksum/manifest | Snapshots missing or incomplete |
| Database logs | PITR range, continuity, version compatibility | Missing WAL/binlog/transaction logs |
| KMS/keys | Key availability, access, rotation/recovery plan | Unable to decrypt backups |
| Secrets | Controlled re-issuance/recovery plan | Using old leaked tokens |
| Images/artifacts | Digests, registry/access, provenance | Unable to build exact application version |
| IaC / configuration | Commits and module/environment inventory | Drift, missing service settings |
| IAM / RBAC | Restore identities, least privilege, grants | Restored workload fails to run or is over-privileged |
| Network / DNS / TLS | Routes, SGs, cert trust, endpoints, failover | Unintended exposure or unreachable services |
| Storage / object refs | Version IDs, encryption metadata, lifecycle | DB points to nonexistent objects |
| Message queue | Offsets, dedup, idempotency policies, DLQ | Duplicate transactions/notifications |
| Observability | Audit sources, sinks, clocks, alert routing | Restored without forensic visibility |
| Vendor dependencies | Contracts, exports, APIs, availability | Dependent service unready |
| Human authority | Roles, emergency access, approvals, on-call | Nobody authorized/able to execute restore |

**Every mandatory dependency must have an owner, recovery strategy, and verification criteria.** If DR relies on a provider, clarify which parts the provider handles and which parts the customer must configure/test.

### 4.2. Dependency Ordering

You do not always restore the database before the application. You may need to prepare networking, service identities, KMS, and the database engine before backups can even be read. Then restore data, deploy apps, reconcile queues, enable traffic, and verify security controls. Sequence must follow the specific architecture rather than forcing a rigid universal order.

## 5. Designing an Isolated Test Environment

Restore tests can **create new risks** if production data, credentials, or routes are left uncontrolled.

### 5.1. Isolation Principles

- Use separate test accounts/projects/clusters/namespaces or recovery networks where possible.
- Never overwrite production databases/buckets; default to **restoring to a new target**.
- Separate test DNS hostnames and routing; prevent tests from accidentally receiving production traffic.
- Block unnecessary outbound traffic, especially email, payments, webhooks, and third-party integrations.
- Disable or mock side effects like billing, notifications, and invoicing.
- Use fake test identities and replacement secrets; do not activate production tokens in test environments.
- Scope IAM, KMS grants, and permissions to data sources/backups per plan.
- Control access to sensitive data: masking/tokenization or approved equivalent testing methods.
- Log tester activities and backup repository access.
- Define cleanup, retention, and proof of deleting test copies once no longer needed.
- Account for resource costs, quotas, and blast radius of stress/restore drills.

### 5.2. "Copying Production Snapshots to Staging" Is Not Automatically Safe

A snapshot may contain customer data, session tokens, API keys, PII, or regulated data. Renaming an environment does not turn sensitive data into test data. Obtain data owner/privacy review and apply protections, or choose **synthetic recovery canary / controlled masked subset** methods.

For encrypted backups, granting decryption rights to the DR test environment is also a security decision requiring review and auditing.

### 5.3. Runbooks Need a Kill Switch

If a test unexpectedly sends real emails, connects to vendors, or pushes data to improper targets, the team needs **stop conditions**, decision-makers, isolation procedures, and cleanup. Never run destructive drills on production without authorization.

## 6. Preflight Before a Restore Test

Before starting, confirm:

1. **Authorization:** approver, environment, time window, data scope, and impact level.
2. **Scenario:** failure scenario, backup source, and test purpose.
3. **RPO/RTO:** targets, start/end points, and measurement method.
4. **Recovery point:** recovery timestamp, backup ID, object/database versions, log chain.
5. **Source integrity:** manifest/checksums, copy status, and appropriate chain of custody.
6. **Destination readiness:** network isolation, capacity, storage, compute, quotas, IAM.
7. **Keys and secrets:** scoped decryption grants, key-unavailable contingency.
8. **Runbook and owners:** step owners, backup operators, escalations.
9. **Expected invariants:** which data, privileges, and business rules must hold.
10. **Evidence plan:** timestamps, metrics, event refs, and artifacts/configs to capture.
11. **Monitoring:** verify log collectors, audits, alerts, and test reports do not leak data.
12. **Safety:** side-effect suppression, cleanup, stop conditions, vendor coordination.
13. **Baseline:** confirm test destination state prior to restore.
14. **Failure handling:** if restore fails, what status to report and how to capture diagnostic data.
15. **Exit criteria:** conditions to declare success, degraded success, or failure.

### 6.1. Recovery Test ID and Traceability

A test run should have an immutable ID like `DR-TEST-2026-EXAMPLE-01`, linking:
- backup recovery point ID;
- source data/system and restore target;
- environment/region and account;
- release/config/IaC version;
- checklist/verification plan version;
- operator, approver, and verifier;
- logs/metrics/evidence artifacts;
- findings and retest results.

Do not store full secrets or customer data in trackers simply so others can "re-run."

## 7. Structured Restore Test Plan

The YAML example is **an academic template only**, not a cloud provider or real restore tool configuration.

```yaml
restore_test_plan:
  id: "DR-TEST-EXAMPLE-01"
  service: "SECURITY_SECURITY_ASSURANCE"
  scenario: "Primary-region unavailable"
  version: "1.0"
  scope:
    source_environment: "production"
    destination_environment: "isolated-dr-test"
    source_region: "<primary-region>"
    destination_region: "<approved-dr-region>"
    components:
      - metadata-database
      - document-object-storage
      - application-api
      - export-queue-and-worker
      - security-audit
    excluded: ["<declared-untested-dependency>"]
  approvals:
    change_id: "<approved-change-record>"
    authorized_operator: "<operator-role>"
    data_owner: "<authorized-data-owner>"
    risk_owner: "<risk-owner>"
  objectives:
    rpo_minutes: 15
    rto_minutes: 60
    measurement_origin: "simulated-outage-start"
    recovery_complete_when:
      - "data integrity invariants pass"
      - "critical business paths pass"
      - "required security controls pass"
      - "audit and detection operational"
  recovery_point:
    backup_manifest_ref: "<protected-backup-manifest>"
    consistency_point_utc: "<UTC-timestamp>"
    log_chain_ref: "<pitr-logs-if-applicable>"
  isolation:
    network_profile_ref: "<approved-network-policy>"
    outbound_side_effects: "blocked-or-mocked"
    credentials: "test-scoped-identities"
    sensitive_data_handling_ref: "<privacy-approved-method>"
  evidence:
    timestamps: "UTC"
    output_store: "<restricted-evidence-vault>"
    use_redacted_references: true
  safety:
    stop_conditions:
      - "unexpected-production-traffic"
      - "sensitive-data-leak"
      - "unauthorized-resource-modification"
    rollback_and_cleanup_ref: "<approved-procedure>"
  validation:
    functional_test_suite: "<business-invariants>"
    data_integrity_suite: "<data-consistency-checks>"
    security_test_suite: "<iam-network-tenant-isolation>"
    logging_canary_ref: "<security-logging-test>"
  decision:
    pass_policy_ref: "<approved-recovery-gate>"
    owner: "<authorized-recovery-reviewer>"
```

**The 15/60-minute targets in the example are not universal recommendations.** Targets must be approved by BIA/risk owners. A test may specify different RPO/RTO values per service or critical business capability.

## 8. End-to-End Restore Test Execution Steps

```mermaid
flowchart TD
    A["Scope, BIA, objectives, authorization"] --> B["Select backup point + verify manifest"]
    B --> C["Prepare isolated target, IAM, network, KMS"]
    C --> D["Restore data / configs / dependencies"]
    D --> E{"Restore tool reports success?"}
    E -->|"No"| F["Preserve errors, root-cause, finding"]
    E -->|"Yes"| G["Validate data integrity + app invariants"]
    G --> H["Validate IAM / network / TLS / audit"]
    H --> I["Measure RPO / RTO + verify exit criteria"]
    I --> J{"Sufficient evidence for PASS?"}
    J -->|"No"| K["Fail / partial / inconclusive + action"]
    J -->|"Yes"| L["Review + scoped assurance decision"]
    F --> M["Remediate / choose another point / retest"]
    K --> M
    M --> B
    L --> N["Safe cleanup + drift/recurrence monitoring"]
```

### Step 1 — Confirm Preconditions and Record Timestamps

Snapshot the test environment state, source backup manifest, and policy version. Mark milestones:
- simulated outage/incident time;
- approval/decision time;
- restore initiated;
- data restore completed;
- service technically started;
- functional checks completed;
- security checks completed;
- business recovery accepted.

Distinguish **operation finished** from **service safely recovered** to avoid falsely low RTO reports.

### Step 2 — Select a Trusted Recovery Point

Know which snapshots, transaction logs, or object versions map to the recovery point and their consistency state. In ransomware/compromise scenarios, picking the "latest" snapshot may recreate malware or bad permissions. You may need to select a **last known good** point after timeline investigation, weighing RPO and preserving evidence.

### Step 3 — Prepare a Safe Target

Create an isolated environment with least privilege, network policies, and required resources. Initialize logging, auditing, and test monitoring. Do not blindly copy production DNS/secrets/IAM.

### Step 4 — Restore Dependencies and Data

Execute the platform runbook: keys/identity, storage, database engine, logs, configs, application images, messaging, and ingress. Every command/change must be appropriately logged/audited. If a step fails, stop or take approved failure handling; never "force" outside the plan.

### Step 5 — Perform Technical Data Verification

Verify checksums/integrity, schemas, transaction boundaries, object references, constraints, encryption/decryption, and critical data cases. State whether full restoration or only a subset was tested.

### Step 6 — Perform End-to-End Business Testing

Use test accounts and test resources:
- a user in tenant A successfully creates and downloads document A;
- user B is denied access to document A if unshared;
- valid export jobs produce accurate outputs;
- idempotent retries do not duplicate side effects;
- pending queue jobs reconcile;
- API/worker/database/object storage integrate properly.

### Step 7 — Verify Security Posture

Compare IAM, networking, TLS, KMS, secret lifecycles, logging, data isolation, and vulnerability posture against the approved recovery baseline. A DR environment that boots up with public buckets or disabled audit logs **fails security recovery**.

### Step 8 — Measure Objectives and Record Findings

Calculate RPO using the **validated consistency point** and RTO at the defined recovery acceptance milestone. Record uncertainties, skipped dependencies, unverified data, and time-bound exceptions.

### Step 9 — Conclude, Clean Up, and Follow Up

Verifiers review evidence, decide statuses, assign corrective actions, and schedule retests. Finally, clean up test copies/secrets/temporary permissions per policy, confirm zero outbound traffic remains, and update the runbook.

## 9. Measuring RPO/RTO Accurately with a Timeline

Suppose a restore test for service A has a 15-minute RPO target and a 60-minute RTO target.

| UTC Milestone | Meaning | Evidence Source |
| --- | --- | --- |
| 14:00 | Simulated primary loss, measurement starts per plan | Exercise coordinator record |
| 14:03 | Incident declared, on-call acknowledges | On-call log |
| 14:08 | Operator granted recovery permissions | IAM audit/change record |
| 14:14 | Restore job started | Restore API/job ID |
| 14:29 | Database restore completed | Engine logs, not end-state |
| 14:36 | API and workers started | Deployment state |
| 14:43 | Data integrity and object refs checks pass | Verification run |
| 14:48 | Positive/negative business/security tests pass | Test run + audit |
| 14:55 | Reviewer confirms recovery capability per exit criteria | Decision record |
| 13:47 | Latest consistently restored data | Validated recovery point |

Measured RPO: 14:00 minus 13:47 = **13 minutes**; RTO per plan: 14:55 minus 14:00 = **55 minutes**. Under tested conditions, the illustrative result meets both objectives. However, if it is unknown where data committed after 13:47 was stored, conclude only per the **verified consistency point**, without extrapolating that all data types share the same RPO.

### 9.1. Measuring Per-Component and End-to-End

| Component | Recovery Point | Restore Completion | Verification Status |
| --- | --- | --- | --- |
| DB metadata | 13:47 | 14:29 | Logical checks pass |
| Object storage | 13:44 | 14:31 | Referenced objects available within test scope |
| Queue state | 13:50 | 14:37 | Pending/retry reconciliation passes |
| API/worker | Tied to artifact digest | 14:36 | Security + functional tests pass |
| Audit/detection | Source/stream state | 14:48 | Canary observable |

This table illustrates that **recovery points are not necessarily simultaneous**. If DB metadata says an object was created at 13:46 while object storage only holds data up to 13:44, independent per-component restores can create inconsistent data. An **application-consistent recovery plan** and cross-system reconciliation tests are essential.

### 9.2. Do Not Mask Failures with Averages

If 9 out of 10 services meet RTO while the service handling critical payments misses it, "90% success" cannot prove full business capability. Evaluate by **critical service/dependency**, not just job percentages.

## 10. Database Restore: Consistency and Point-in-Time Recovery

Databases are often the hardest component due to transaction consistency, schema/version compatibility, and log continuity requirements.

### 10.1. Physical Backups, Logical Backups, and Snapshots

| Type | Common Characteristics | What to Test |
| --- | --- | --- |
| **Physical/base backup** | Backs up DB engine files/state via supported mechanisms | Recovery tool, engine version, logs/manifests, recovery startup |
| **Logical dump** | Exports schemas and data in logical format | Import, roles/extensions, constraints, compatibility |
| **Storage snapshot** | Point-in-time block/volume/object capture | Crash/application consistency and snapshot coordination |
| **Incremental/differential** | Stores only changes relative to a baseline | Complete chain/metadata, no missing base |
| **PITR** | Uses base/snapshot plus transaction logs to a timestamp | Log continuity, target time, transaction boundaries |
| **Managed backup service** | Provider manages part of the operations | Config, eligibility, IAM/KMS, restored instance and data tests |

Do not confuse **snapshot completion timestamp** with a safely usable logical consistent transaction point, especially when an application stores data across multiple services.

### 10.2. PostgreSQL: Illustrative Example, Not Production Commands

For PostgreSQL, **logical dumps** can produce custom formats restorable via `pg_restore`. The commands below are illustrative on an **organization-controlled test database**; this lesson does not execute them.

```bash
# On an authorized test machine: list contents of a custom/directory/tar archive
# supported by pg_restore. Never put passwords on the command line or in logs.
pg_restore --list /approved-test-backups/documents.dump

# Example restoring a matching archive into a prepared TEST database,
# DO NOT use a production connection string.
pg_restore \
  --dbname=documents_restore_test \
  --no-owner \
  --no-privileges \
  --verbose \
  /approved-test-backups/documents.dump

# Execute only after database users, extensions, schema compatibility,
# migrations, and result verification policies are approved.
```

**Important limitations:**
- `pg_restore` applies to formats produced by `pg_dump` for `pg_restore`; **do not use this command as-is for plain SQL dumps**; plain SQL is typically loaded using an appropriate SQL client.
- `--no-owner` and `--no-privileges` alter ownership/grant restoration; **configure and verify test environment roles/permissions**, and do not treat this restore as full verification of IAM/DB grants.
- Dump files can contain sensitive data; do not distribute or use them in unauthorized labs.
- Logical restores do not automatically equal PITR to a specific timestamp.
- If the backup is a **physical backup** from a mechanism like `pg_basebackup`, restoration methods, transaction logs, and checks must match that backup type; never treat `pg_restore` as a universal tool for all backups.
- Command success does not replace schema, tenant data, object reference, and business correctness checks.

### 10.3. PITR Requires Verifying the Recovery Log Chain

With base backups and WAL/transaction logs, tests must:
- Select a compatible base and sufficient log segments up to the target.
- Verify no missing log segments or retention-deleted logs.
- Check backup/log read permissions and keys.
- Confirm the target recovery timestamp/transaction is supported.
- Distinguish committed from uncommitted transactions per engine semantics.
- Check schema migrations and compatibility with the app version.
- Reconcile records at known timestamps using trusted test transactions.
- Record the achieved recovery point and potentially lost data after that point.

Never claim PITR supports every timestamp merely because a provider offers a feature by that name; inspect **retention windows, log continuity, and restore tests**.

### 10.4. Multi-Layer Integrity Verification

1. **Byte/integrity level:** checksums/manifests match where supported.
2. **Engine level:** database opens, metadata/system catalogs are intact, no known corruption reported.
3. **Schema level:** migration versions, tables, constraints, indexes, and extensions.
4. **Logical level:** data relations, foreign keys, and business invariants.
5. **Application level:** business APIs read/write accurately.
6. **Security level:** roles, row-level security (if used), tenant authorization, auditing, and encryption.
7. **Historical point level:** did recovery genuinely stop at the requested point without replaying unplanned transactions?

A valid checksum **does not prove business content was valid at backup time**. Corrupted business data written before backup can pass every hash check.

## 11. Object Storage, Files, and Versioned Objects

An application storing metadata in a database and file content in object storage must restore **both content and links**.

### 11.1. Properties Typically Requiring Verification

- Required object IDs/keys and versions still exist.
- Metadata: content type, size, retention tags, custom attributes where present.
- Checksums/hashes via reliable mechanisms, rather than blindly treating ETag as a content checksum in all cases.
- Object encryption/KMS permissions post-restore.
- Bucket/container policies, public-access blocks, and access logging.
- Lifecycle/retention/deletion/immutability policies have not been loosened.
- Event notifications do not trigger unexpected side effects when recreating objects.
- Database references point to the correct object versions and tenants.
- Do old signed download links remain valid outside policy?
- Backup/replication of delete markers and previous versions have appropriate semantics.

### 11.2. Versioning Alone Is Not an Immutable Backup

Enabling versioning helps recover older versions, but remains subject to version deletion permissions, retention/locks, replication, access, encryption, and compromised-account blast radius. If the threat model includes ransomware or admin compromise, evaluate **separation of duties and cross-account/offsite/immutable copies per platform capabilities**.

### 11.3. Tenant-Scoped Partial Restore

A tenant may request restoring a subset of data. Design:
- verified tenant/resource ownership and scope;
- related tables/indexes/objects;
- consistent point between metadata and files;
- impact on other tenants;
- access permissions and auditing of restored data;
- handling object versions and conflicts with current data;
- how to roll back if merge restore fails.

**Never copy all data back into production to filter afterward.** Partial restores are particularly prone to cross-tenant leaks if object IDs and authorization mappings are not verified.

## 12. Queues, Event Streams, and Asynchronous Workflows

A safe recovery point must consider pending/in-flight tasks, idempotency, and external side effects.

### 12.1. Common Risks

- Restoring DB to 13:47 while the queue holds messages published at 13:55.
- Workers replaying a job that already produced output or sent email before the outage.
- Consumer offsets rolled back while external payments already completed.
- Dead-letter queues containing unprocessed jobs.
- New message schemas incompatible with older worker images.
- Queue metadata remaining while referenced payloads/objects were lost.
- Credentials/authorization contexts inside jobs expired or revoked.

### 12.2. Questions to Answer

1. Is the queue the **source of truth** or merely a projection of job state in the DB?
2. Which side effects from producers/consumers cannot be rolled back?
3. Do redeliveries have idempotency keys, and where are those keys stored?
4. When restoring backward in time, are post-milestone events reconciled?
5. Are permissions/tenant contexts inside jobs re-verified upon processing?
6. During tests, are external integrations mocked/sandboxed to prevent real dispatches?
7. Is monitoring in place for retries, DLQs, missing outputs, and duplicate processing?
8. Is there manual reconciliation/approval for transactions that cannot be safely replayed?

### 12.3. Never Promise "Exactly Once" Just Because the Queue Acked

Many messaging systems have at-least-once semantics, and redelivered events can cause double processing without idempotent design. Tests should deliberately replay a processed test job to verify **no duplicate business side effects occur beyond limits**.

### 12.4. Business Invariant Examples

| Flow | Positive Test | Negative / Failure Test |
| --- | --- | --- |
| Document export | Valid job creates exactly one output | Retry creates no unauthorized or duplicate output |
| Notification | One notification properly recorded | Replay sends no real emails during sandbox test |
| Billing | Invoice state matches ledger | Duplicate event creates no second charge |
| Document upload | Objects and metadata link accurately | Missing object detected without leaking another tenant's data |
| Policy update | New permissions take effect properly | Restore does not resurrect revoked tokens/roles outside policy |

## 13. Testing Security Posture After Restore

Security is a defining trait of **security assurance**. Checking only API health can restore **availability** while undermining **confidentiality and integrity**.

### 13.1. IAM and Privileged Access

Verify:
- Role/permission bindings for human, service, and break-glass accounts.
- Cloud/resource policies on databases, object storage, KMS.
- Kubernetes RBAC, service accounts, and workload identities.
- Temporary permissions granted during DR have been revoked.
- Identities disabled/compromised before the disaster are not erroneously restored.
- Audit channels for privileged operations are functioning.
- Positive access for legitimate services and negative tests for unauthorized identities.

**Restoring old IAM policy files can accidentally reinstate revoked privileges**; maintain a trusted source of truth for desired post-recovery permissions.

### 13.2. Networking and Routing

Verify:
- Databases, admin APIs, and secret stores are not publicly exposed beyond design.
- DNS failover, ingress/egress, proxies/NAT, and private endpoints.
- Security groups/ACLs/NetworkPolicies select the right resources in DR.
- Dual-stack IPv4/IPv6 if supported in the environment.
- WAF/API gateways are not bypassed via public origins.
- Required connectivity works and disallowed paths are blocked.
- Recovery/test environments lack outbound paths that leak data.

### 13.3. Encryption, Secrets, and Certificates

Ensure:
- Backups decrypt validly with scoped keys.
- Certificates/TLS trust, mTLS, and KMS grants are compatible with the new region.
- Compromised keys/secrets are rotated/revoked per incident response.
- No hardcoded secrets in runbooks or test results.
- Rotation/expiration does not break the service right after restore.
- Key access and secret read auditing are operational.

### 13.4. Logging and Detection

- Cloud/cluster/application audit events are still generated.
- Canary events reach sinks/SIEM/archives within DR scope.
- Incident responders can query the right data.
- Logs do not contain unnecessary customer data or credentials.
- Alert routing works when workloads run in the DR region.
- Detection/source health reports missing data instead of failing silently.

### 13.5. Vulnerabilities and Image Provenance

Restoring backed-up images can reintroduce OS/library versions with CVEs or unverified images. Cross-check artifact digests, patch baselines, dependency/OS versions, security scans, and scoped exception policies.

**Recovery does not mean redeploying every old configuration verbatim.** When an incident involves compromise or known vulnerabilities, select a safe recovery state per runbook and re-verify controls.

## 14. Cyber Recovery: Restoring from a Trusted Point

Recovering after ransomware or cloud-account compromise is harder than pure infrastructure failure: backups, IAM, runners, audit logs, and backup repository management **may also fall within the compromised scope**.

### 14.1. "Last Backup" Differs from "Last Known Good"

The latest backup may already contain:
- malware/persistence in images, startup scripts, or database fields;
- invalid privileged identities/ACLs;
- ransomware-encrypted/corrupted files;
- maliciously altered automation or CI/CD configs;
- data tampered with before detection.

Construct a compromise timeline with clear **confidence levels**, evaluating candidate recovery points and cross-checking independent sources.

### 14.2. Controlled Clean Recovery Model

1. **Preserve evidence:** retain originals and logs needed for investigation; do not destroy evidence for fast restore.
2. **Assess trust boundary:** which control planes, KMS, IdP, backup repos, or build pipelines could be affected?
3. **Select candidate point:** choose milestone based on timeline, malware/IOC evidence, and business RPO trade-offs.
4. **Build clean environment:** use known-good infrastructure images/configs, separate identities, and dedicated controls.
5. **Restore only needed data:** inspect before bringing back executables/configs/scripts.
6. **Rotate/revoke compromised credentials:** follow authorized response procedures.
7. **Verify containment and hardening:** ensure old attack vectors remain closed.
8. **Validate business data and security:** positive/negative checks, logging, backup health.
9. **Monitor for recurrence:** detect post-restore compromise indicators, drift, and anomalies.
10. **Document residual risk:** unverifiable areas, durations, and limitations.

No single antivirus scan or checksum proves an entire backup is "clean." Cyber recovery relies on multiple evidence sources, incident scope, and risk decisions.

### 14.3. Immutable/Offsite/Air-Gapped: Understanding the Limits

- **Immutable backups** can limit deletion/modification during protected retention, though key/admin risks and provider models still need review.
- **Cross-region** may still be affected by shared IAM or organization-wide compromise.
- **Cross-account** can reduce blast radius if privilege boundaries are truly separated.
- **Air-gapped/offline** increases independence but imposes operational, refresh, and read-test requirements.
- **Encryption** protects confidentiality but does not prove data integrity, malware absence, or recoverability.

## 15. Recovery Runbooks and Execution Accountability

### 15.1. Every Step Needs Entry/Exit Conditions

A usable runbook should specify:
- Preconditions, approvals, identities, and environments.
- Input backup IDs/manifests/key references.
- Versioned commands/tools and error handling.
- Expected output and verification methods.
- Step owners and escalations.
- Quota/capacity/network requirements.
- Side effects and stop conditions.
- Post-test rollback/cleanup behavior.
- Controlled evidence capture.
- Recovery completion/acceptance criteria.

### 15.2. Do Not Store Credentials in Runbooks

Do not place passwords, API keys, tokens, or private keys in docs/CLI commands for "convenience." Use temporary access mechanisms, secret managers, role assumption, or controlled workflows. If users are compromised, re-issuance workflows must evaluate trust before restoring access.

### 15.3. Test the Human Factor

Have an operator other than the runbook author execute it in an authorized environment to uncover:
- Steps missing parameters or conditions.
- Practical access permissions mismatches.
- Documentation relying on a single person or communication channel.
- Unreachable runbooks when the primary region/network fails.
- Missing dependency ordering or escalation paths.
- Unassigned security verification steps.
- Time pressure causing data integrity tests to be skipped.

**A runbook that has only been read through is not proven executable during a disaster.**

### 15.4. Automate, But With Controls

Automation reduces manual steps, yet a restore script targeting the wrong destination can overwrite production data. Require:
- hard-coded guardrails or reviewed destination allowlists;
- separated test and production accounts/credentials;
- mandatory approval for destructive steps;
- idempotency/rollback where supported;
- dry-run/plan capabilities as appropriate;
- structured logs;
- tested automation versions and integrity/provenance;
- stop conditions and post-run cleanup verification.

Never habitually use `--force` or disable security controls just to make a test PASS.

## 16. Positive, Negative, and Failure-Path Tests

A Restore test supporting assurance must verify **allowed states**, **blocked states**, and **missing/corrupted conditions**.

### 16.1. Security and Business Matrix

| Test ID | Check | Expected Result | Meaning |
| --- | --- | --- | --- |
| `RT-01` | User A downloads test document belonging to A | ALLOW | Data and app operate |
| `RT-02` | User B downloads unshared document A | DENY | Tenant isolation preserved |
| `RT-03` | Worker reads authorized object | ALLOW | IAM and object refs valid |
| `RT-04` | Worker reads out-of-scope bucket | DENY | Least privilege |
| `RT-05` | Internet accesses private DB | DENY | Network baseline |
| `RT-06` | App reads DB with valid credentials | ALLOW | Dependency works |
| `RT-07` | Restore canary log reaches archive | PRESENT | Auditability |
| `RT-08` | Unauthorized identity attempts to delete backup | DENY | Backup protection |
| `RT-09` | Retry already-processed export test job | NO DUPLICATE | Idempotency |
| `RT-10` | Match DB object refs against storage | CONSISTENT | Cross-system integrity |
| `RT-11` | Client verifies TLS hostname/cert | VALID | Channel security |
| `RT-12` | Operator recovers via runbook within scope | SUCCESS OR DOCUMENTED FAILURE | Operability |
| `RT-13` | Restore with a corrupted backup in lab | FAIL SAFELY + ALERT | Failure handling |
| `RT-14` | Encrypted backup with key unavailable in sandbox | FAIL + REPORT GAP | Key dependency |
| `RT-15` | Secondary region recovery | MEETS APPROVED EXIT CRITERIA | DR scope |
| `RT-16` | Test environment attempts to send real webhook | BLOCKED | Isolation |

This is an **illustrative test plan**. Never run destructive tests or try deleting production backups without authorization. Negative tests should use test identities and fixtures designed not to affect live resources.

### 16.2. Distinguishing Outcomes

| Status | Meaning |
| --- | --- |
| `PASS` | All tested acceptance criteria met within scope |
| `FAIL` | Verified condition unmet |
| `PARTIAL` | Some objectives met, others unmet |
| `INCONCLUSIVE` | Insufficient evidence/preconditions to conclude |
| `NOT_RUN` | Check not yet executed |
| `BLOCKED` | Safety/permission/environmental condition prevented test continuation |
| `EXCEPTION_APPROVED` | Risk owner grants time-bound acceptance for missing control, **not** PASS |

**A step exiting with code 0 does not automatically make the entire Restore test PASS.**

### 16.3. Positive Controls Help Interpret Negative Tests

If user B cannot download object A, confirm user A can download it, API/DB/object store are operational, and token B is valid. If all requests time out because the database is down, you cannot claim authorization properly denied access.

Similarly, if a test identity cannot delete a backup, verify the identity authenticates properly, the endpoint is reachable, and policy caused the denial—do not mistake a DNS error for IAM protection evidence.

## 17. Data Integrity: More Than Checksums

A hash/checksum can prove **an object's bytes match a trusted manifest**. It does not prove business transactions are valid or all related data exists.

### 17.1. Four Layers of Integrity

1. **Physical:** files/blocks readable, backup manifest valid, no known corruption.
2. **Database/logical:** tables/constraints/indexes, row counts, critical relations, schema versions.
3. **Cross-system:** DB records ↔ objects ↔ events/queues ↔ derived data correlate.
4. **Business invariants:** business rules remain unbroken: owners, balances, document versions, authorizations, job states.

Examples:
- A metadata record references only existing object versions.
- Transactions committed prior to the recovery point are present per engine semantics.
- Canceled jobs produce no output post-restore.
- Documents belonging to tenant A do not appear in tenant B's listings.
- Invoices are not created twice due to event replay.

### 17.2. Data Validation Without Reading Customer Data Directly

Prefer synthetic canaries, scoped counts, keyed checksums, reconciliation, and queries approved per data classification. If sensitive production data must be processed for verification, enforce appropriate permissions/scope and protections; **never export raw customer rows or object contents into test reports**.

### 17.3. Choosing Representative Test Data

A few newly created records may not be representative:
- large datasets and old object versions;
- historical schema migrations;
- Unicode/file encodings;
- expired/soft-deleted records;
- valid cross-tenant sharing;
- queue retry and failure states;
- encryption key rotations;
- secondary regions.

Design coverage by risk and document limitations. Never claim "all data verified" from small samples.

## 18. Cloud and Kubernetes Platform Recovery

A containerized system also requires restoring **infrastructure, policies, workload identities, and operations**.

### 18.1. Controls to Verify

| Layer | What Must Be Restored | Tests to Execute |
| --- | --- | --- |
| Cloud account/organization | Guardrails, IAM, auditing, and service policies | Privileged access negative tests |
| Network | VPC/subnets/routes/SGs/DNS/ingress | Allowed/denied connectivity |
| Kubernetes control plane | API config, RBAC/admission, CNI assumptions | Policy enforcement and auditing |
| Nodes/runtime | Supported images, patching, resource/OS baseline | Pod runtime restrictions |
| Workloads | Images by digest, configs, service accounts | Service startup + integrity/provenance |
| Secrets/KMS | Trusted keys, secret delivery, certs | TLS/secret access/rotation |
| Data services | DB, storage, queues | Recovery point + business invariants |
| Logging | Sources/sinks, archives, alerts | End-to-end canary |
| Backup/DR | Policies, schedules, retention, next backup | Backup after restore, restore readiness |

### 18.2. Existing YAML Objects Do Not Equal Effective Controls

A Kubernetes NetworkPolicy may be restored as an object yet the CNI in the DR cluster does not enforce it; Pod Security policies may be in `warn` mode rather than `enforce`; service accounts may point to the wrong cloud roles. Perform **runtime readback** and positive/negative tests.

### 18.3. DR Regions May Differ from Production

Differences can lie in supported managed services, capacity quotas, key regions, identity federation, TLS certificates, outbound IPs, data residency, availability zone topology, or node images. Never assume two regions are equivalent just because they use the same Terraform module.

## 19. Evidence and Chain of Custody in Restore Tests

A passing report is valuable when a reviewer can **verify it references the exact backup source, target, versions, timestamps, and outcomes**.

### 19.1. Required Evidence

- Approved test plan/runbook and revision.
- Incident/exercise scenario, scope, backup IDs/manifests.
- Source timestamps, execution times, timezones, and operators.
- Destination environment/account/region IDs.
- Non-sensitive IAM role/credential metadata.
- Redacted restore job records and error logs.
- Database/object integrity reports.
- Functional positive/negative test outputs.
- Security baseline/effective config snapshots.
- Logging canary and alert verification.
- Proven recovery point, RPO/RTO calculations.
- Failures, deviations, unknowns, and excluded resources.
- Risk acceptance/approvals if results are conditional.
- Cleanup evidence for temporary resources/permissions/data.
- Reviewer sign-off, action register, and retest links.

### 19.2. Recording Confidence and Limitations

Some recovery points are only inferred from snapshot timestamps; source logs may not cover all transactions; some vendor APIs provide incomplete evidence. Distinguish:
- **VERIFIED:** tests/evidence sufficient for the criterion.
- **SUPPORTED WITH LIMITATIONS:** evidence exists, but scope/precision is limited.
- **INFERRED:** deduced from indicators without behavior verification.
- **UNKNOWN:** missing sources or unverifiable.
- **CONTRADICTORY:** two evidence sources disagree.

**Never record UNKNOWN as PASS.** A test may pass availability yet leave integrity or confidentiality unproven; reports must state each separately.

### 19.3. Evidence Protection

Restore logs sometimes contain object paths, usernames, connection strings, or tenant names. Apply redaction, encryption, access controls, retention, and references to restricted evidence vaults. Never paste production backups into open chats/docs just for illustration.

## 20. Sample Restore Test Result Record

```yaml
restore_test_result:
  test_id: "DR-TEST-EXAMPLE-01"
  service: "SECURITY_SECURITY_ASSURANCE"
  performed_at: "<UTC-timestamp>"
  operator: "<authorized-operator>"
  reviewer: "<authorized-verifier>"
  test_plan_ref: "<approved-plan-version>"

  scope:
    source_environment: "production"
    recovery_environment: "isolated-dr-test"
    source_region: "<source-region>"
    destination_region: "<target-region>"
    components:
      - "metadata-db"
      - "object-storage"
      - "document-api"
      - "export-worker"
      - "audit-logging"
    exclusions: ["<explicitly-untested-component>"]

  recovery_point:
    source_backup_ids: ["<backup-id>"]
    manifest_and_integrity_ref: "<manifest-evidence>"
    selected_consistency_point: "<UTC-timestamp>"
    transaction_log_ref: "<if-applicable>"
    known_good_assessment_ref: "<cyber-recovery-if-applicable>"

  objectives:
    rpo_minutes: 15
    rto_minutes: 60
    timing_definition_ref: "<approved-sla-or-bia>"
    simulated_disruption_at: "<UTC-timestamp>"
    validated_recovery_point_at: "<UTC-timestamp>"
    recovery_accepted_at: "<UTC-timestamp>"
    measured_rpo_minutes: "<derived-measurement>"
    measured_rto_minutes: "<derived-measurement>"

  restore_execution:
    job_refs: ["<restricted-job-log-reference>"]
    infrastructure_config_ref: "<iac-commit>"
    application_digest_ref: "<release-digest>"
    destination_effective_state_ref: "<runtime-snapshot>"
    errors_and_deviations: ["<error-ref-or-none>"]

  validation:
    physical_integrity_ref: "<checksum-and-manifest>"
    logical_integrity_ref: "<database-validation-run>"
    cross_system_consistency_ref: "<db-object-queue-reconciliation>"
    business_function_tests_ref: "<positive-test-results>"
    security_negative_tests_ref: "<tenant-iam-network-results>"
    tls_kms_secret_tests_ref: "<security-dependency-results>"
    logging_canary_ref: "<audit-alert-results>"
    side_effect_safety_ref: "<test-isolation-verification>"

  findings:
    open: ["<finding-id>"]
    fixed_and_retested: ["<finding-id>"]
    accepted_exceptions: ["<exception-id>"]
    untested_risks: ["<risk-or-coverage-gap>"]

  cleanup:
    temporary_data_deletion_ref: "<cleanup-verification>"
    temporary_permissions_revoked_ref: "<iam-audit>"
    outbound_routes_reset_ref: "<network-verification>"

  decision:
    status: "<pass|partial|fail|inconclusive|conditional>"
    reviewed_at: "<UTC-timestamp>"
    approved_by: "<authorized-risk-or-dr-owner>"
    claims_supported: ["CLM-DR-RESTORE-01"]
    limitations: ["<evidence-and-scope-limits>"]
    next_test_trigger: "<schedule-or-change>"
```

**This YAML template is an academic example, not an executed result.** Placeholders must be replaced with real evidence. Do not add customer data, secrets, or physical keys to the result record.

## 21. Findings and Remediation Plans

When tests fail, create actionable findings rather than writing generic "test failed" notes.

### 21.1. Example Finding: Missing Backup Decryption Permission

**Finding ID:** `DR-FIND-004`

**Observed:** the restore job in the DR region could not decrypt backups using the current identity; emergency permission grants required manual actions outside the runbook.

**Expected:** authorized operators can trigger decryption/recovery workflows under approved key policies, with auditing and least-privilege conditions.

**Risk:** RTO may exceed targets; data and services cannot recover when the primary region is unavailable.

**Possible contributing factors:** key replication/recovery design, IAM grants, policy drift, test coverage, or dependence on key admins in the primary region.

**Remediation:** design/implement appropriate key access at the destination, restrict permissions, add alternate authority, and update the runbook; do not put plaintext keys in tickets.

**Verification:** re-run with an authorized test identity; decrypt test backup, run integrity/business tests, measure RTO, revoke temporary access, and verify audit events.

**Closure:** close only with **retest evidence** on the agreed destination scope, not merely because a ticket or PR updating KMS policy exists.

### 21.2. Minimum Finding Template

| Field | Meaning |
| --- | --- |
| Finding ID/requirement ID | Traceability to control |
| Scenario + tested scope | Fault condition |
| Expected/observed state | Deviation |
| Evidence/ref + timestamps | Verifiable proof |
| Impact/RPO/RTO/security effects | Risk |
| Owner/priority/due | Accountability |
| Temporary mitigation | Risk reduction while awaiting fix |
| Corrective action | Required change |
| Retest criteria | Closure criteria |
| Residual risk/exception | Unmet portion |

### 21.3. Never Close a Finding with an Unverified Patch

For Restore tests, an IaC, KMS grant, runbook, or key policy modification is merely **declared/intended state**. Re-run the restore path or affected path, read back effective runtime state, and update test evidence.

## 22. Integrating Restore Tests into CI/CD and System Changes

Full-region DR drills are not needed on every code commit, but changes capable of breaking recoverability require **risk-proportionate verification**.

### 22.1. Re-Evaluation Triggers

- Database engine/version changes, schema migrations, or PITR policy changes.
- Backup agent, schedule, retention, or storage destination changes.
- KMS key rotations, key policies, trust roots, or IAM role changes.
- Region, cloud account, vendor, or object storage class migrations.
- Terraform module, Kubernetes admission, or service networking changes.
- Queue schema, retry/idempotency, or event retention changes.
- Container image/registry/artifact provenance changes.
- DNS, TLS, IdP, or workload identity changes.
- Data classification, tenant model, retention, or legal constraint changes.
- Vulnerabilities/ransomware scenarios discovered affecting backups.
- Failed restore tests, DR incidents, or backup corruption detected.
- Expiring temporary exceptions.

### 22.2. What Can Pipelines Check Automatically?

- Backup manifest existence/continuity per policy.
- IaC policies for retention, isolation, encryption, and IAM.
- Schema migration rollback/restore compatibility in tests.
- Synthetic data restores in ephemeral environments.
- Application invariants, positive/negative authorization tests.
- Config drift and destination security baselines.
- Restore script linting, runbook versioning, and provenance.
- Log canary and evidence artifact creation.
- Checks ensuring mandatory tests are not silently skipped.

### 22.3. Activities Typically Requiring Separate Periodic Exercises

- Full application restores with real dependencies.
- DR region failover and DNS/traffic cutover.
- Manual break-glass/offline access.
- Controlled recovery after losing KMS/source account.
- Cyber clean-room recovery.
- Multi-team and vendor runbook execution.
- Restores at production-representative load/data volumes.

Do not convert "unit test synthetic restore PASS" into "full DR RTO achieved" without end-to-end timing and security validation.

## 23. Selecting Restore Test Cadence

No single global cadence fits every platform. Schedules should consider:
- Criticality and BIA/RPO/RTO.
- Backup/data change rate.
- Rate of infrastructure and application change.
- Data types and contractual/industry/regional obligations.
- History of test failures and open findings.
- Feasibility of automating isolated tests.
- Dependencies on KMS/identity/vendors.
- Ownership/on-call or tooling changes.
- Incidents, near-misses, or new threat models.
- Unverified gaps from previous tests.

An organization may run **frequent automated small-scope restores** and **less frequent full-scale DR exercises**, triggered by risk changes. Reports must record the last run date of each test type, not just "DR tested recently."

### 23.1. Evidence Freshness

A passing restore from images, schemas, and key policies six months old may no longer represent the current architecture. Link results to config snapshots and compare changes that invalidate prior evidence.

## 24. Release/Assurance Gate Process for Restore Tests

A recovery test can inform release decisions when a release modifies data, schemas, backup/recovery mechanisms, or the control plane.

| Situation | Illustrative Conclusion |
| --- | --- |
| Required restore paths, RPO/RTO, integrity, and security criteria pass | `PASS` for tested scope |
| Backups exist without mandatory restore evidence | `INCOMPLETE / NEEDS_REVIEW` |
| RPO or RTO exceeds approved target | `FAIL` or `BLOCK` per risk policy |
| Restore achieves availability but tenant isolation fails | Security recovery FAIL |
| Unable to decrypt backup with valid keys | Restore FAIL |
| Only a subset passes while a component is excluded | `PARTIAL`, disclose exclusion |
| Vendor/region untested under time-bound exception | `CONDITIONAL` if risk owner permits |
| Test tool fails, environment unavailable, or missing permissions | `INCONCLUSIVE/NOT_RUN`, never PASS |
| Fix deployed but not yet retested | Finding remains open or pending verification |

**Gates must distinguish mandatory controls**, avoiding using average pass rates to mask severe defects.

## 25. Claim – Argument – Evidence for Restore Tests

### 25.1. Scoped Assurance Claim

> **CLM-DR-RESTORE-01:** For the defined data, components, and DR environment in scope, the selected recovery procedures and backup copies restored essential business capabilities within approved RPO/RTO bounds under the tested scenario; required data, access permissions, and security controls were verified; limitations and residual risks are documented.

This claim does **not** assert that all disaster types, all historical backups, all regions, or all compromise cases can be similarly recovered.

### 25.2. Argument

1. Business impact, critical assets, and recovery requirements are approved.
2. Test scenario/scope represents a chosen risk.
3. Backup and dependency inventories have owners and recovery points.
4. Restore environment and testing process are authorized/isolated.
5. Backups are readable/decryptable and apps/dependencies build successfully.
6. Data integrity and transaction/application invariants are verified.
7. Recovery measurements apply exact RPO/RTO milestones and semantics.
8. IAM/network/TLS/secrets/logging and tenant isolation are evaluated.
9. Side effects, queue replay, and data protection are controlled.
10. Evidence supports verification with timestamps, versions, and artifact/config references.
11. Missing checks, failed cases, exceptions, and residual risks are disclosed.
12. Remediation and retests exist for findings; drift/changes trigger revalidation.

### 25.3. Evidence Matrix

| Evidence ID | Artifact | Supports | Limitations |
| --- | --- | --- | --- |
| `EV-REST-01` | BIA, recovery objectives, test scope | Target criteria | Does not prove restore occurred |
| `EV-REST-02` | Backup inventory, manifests, recovery points | Justified copy selection | Checksums do not replace logical integrity |
| `EV-REST-03` | Restore plan/authorization | Controlled execution | Plan is not a result |
| `EV-REST-04` | Target/IaC/IAM/KMS readiness | Dependencies prepared | Effective permissions require testing |
| `EV-REST-05` | Restore job logs and timestamps | Execution/tool completion | Exit 0 is not business recovery |
| `EV-REST-06` | Database/object/queue consistency tests | Data accurate in scope | Does not cover all records if sampled |
| `EV-REST-07` | Business positive tests | Critical functions work | Does not prove unauthorized access is blocked |
| `EV-REST-08` | Security negative tests | IAM/tenant/network restrictions | Require positive controls |
| `EV-REST-09` | TLS/KMS/secret checks | Channel and data protection | Does not prove every key |
| `EV-REST-10` | Logging/detection canary | Forensic visibility intact | Tests only selected path |
| `EV-REST-11` | RPO/RTO calculations/timeline | Recovery objectives measured | Depends on milestones/clock accuracy |
| `EV-REST-12` | Findings, exceptions, cleanup, and retests | Risks governed | Does not mean all gaps closed |

### 25.4. Traceability Structure

```mermaid
flowchart LR
    R["Risk / BIA"] --> SR["Recovery & security requirements"]
    SR --> C["Backup / DR controls"]
    C --> P["Approved restore test plan"]
    P --> X["Execution + recovery point"]
    X --> V["Integrity / function / security validation"]
    V --> E["Evidence + RPO/RTO"]
    E --> F["Findings / corrective actions"]
    F --> D["Assurance decision"]
    D --> M["Retest / monitoring / drift triggers"]
    M --> SR
```

**Claims must never be broader than tests.** Restoring one database in a lab does not support full application/region DR conclusions. Without testing malware-free recovery, do not claim ransomware resilience is proven.

## 26. Governance Metrics for Restore Test Programs

| Metric | Question Answered | What to Avoid |
| --- | --- | --- |
| **Restore coverage** | Which critical services/backup types have been tested? | Counting backup jobs instead of tests |
| **Verified recovery point age** | To what point can we actually recover? | Using backup completion time instead of consistency point |
| **Measured RPO/RTO** | Actual vs. target per scenario? | Omitting decision/verification time when included in plan |
| **Restore success rate by scenario** | Which failure types can we handle? | Mixing file tests into region DR |
| **Integrity check pass rate** | Which data/relations/invariants passed? | Hash pass = business consistency |
| **Security recovery pass rate** | Did IAM/network/logging/tenant isolation pass? | Health check = security pass |
| **Time to get credentials/keys** | How long do privilege and KMS dependencies delay recovery? | Measuring compute restore time alone |
| **Runbook execution error rate** | Which steps are error-prone? | Blaming individuals, ignoring tooling/processes |
| **Unresolved restore findings** | How many gaps have owners/risks? | Closing on PR merge |
| **Restore evidence freshness** | Do results still represent current versions/configs? | Treating one PASS as permanent |
| **Backup isolation/immutability coverage** | Which copies have separate boundaries? | Versioning = immutable |
| **DR environment drift age** | How long has baseline differed from production? | Ignoring the DR region |
| **Recovery cleanup compliance** | Were test data/permissions properly revoked? | Ignoring secondary test risks |
| **Restore drill recurrence failures** | Do fixed issues reappear? | Counting only number of test runs |
| **Cross-team readiness** | Can authorized operators execute the runbook? | Only letting the runbook author test |

Never set a "100% restore success" KPI without denominators and scope: testing only small backups yields a high rate that misrepresents production recoverability.

## 27. Common Mistakes

| Mistake | Why Dangerous | Remediation |
| --- | --- | --- |
| Skipping Restore tests because backup dashboard is green | Fails to test decryption/rebuild/consistency | Evidence-backed controlled restores |
| Running `pg_restore` and checking only exit code | Leaves logic/permissions unverified | Data + business + security tests |
| Restoring one file and claiming full DR | Scope far too narrow | Scope claims to recovery level |
| Measuring only DB restore duration | Omits IAM/network/app verification | End-to-end RTO per plan |
| Backups every 15 minutes means guaranteed 15-minute RPO | Missing logs, consistency lag | Proven recovery point tests |
| Not checking KMS/credentials | Backups cannot be decrypted | Key/identity dependency drills |
| Copying production snapshots to open staging | Data/secret leakage | Isolation/privacy reviews |
| Forgetting to disable webhooks/emails | Tests cause real business side effects | Mocks/egress controls |
| Positive tests only | Tenant B may read A's data | Positive + negative authz tests |
| Restoring DB without object storage | Broken references | Cross-system consistency |
| Replaying queues without checking idempotency | Duplicate emails/payments | Controlled replay tests |
| Restoring old IAM policies | Resurrects revoked privileges | Reconcile trusted current identities |
| DR VPC firewall looser than production | Expands attack surface | Effective network readback |
| Assuming NetworkPolicy YAML blocks traffic | CNI/admission may differ | Enforcement + connectivity tests |
| Testing only the latest backup | Latest copy may be corrupted/compromised | Alternate/known-good point tests |
| Cross-region sharing compromised keys/admins | Not independent against compromise | Threat-model backup boundaries |
| Checking checksums only | Misses business logic errors | Semantic invariants |
| Not logging test errors | Hard to diagnose and retest | Structured run/evidence logs |
| Running restore tests and forgetting cleanup | Secondary exposure risk | Verified cleanup |
| Testing staging on different versions than production | Unrepresentative evidence | Artifact/config matching |
| Closing findings when runbooks are edited | Execution remains unproven | Retest with operators and environment |
| Relying on providers without checking scope | Shared responsibility gaps | Provider evidence + customer tests |
| Omitting NOT_RUN/INCONCLUSIVE | Misstates confidence | Distinct statuses |
| Forgetting DR on schema/app changes | Breaks restore compatibility | Change-triggered revalidation |

## 28. Restore Test Execution Checklist

- [ ] Business impact/risk and critical recovery capabilities identified.
- [ ] RPO/RTO have measurement boundaries and approvals per service/scenario.
- [ ] Test scenario, environment/account/region, and exclusions are clear.
- [ ] Authorization, operator, verifier, data/privacy owner, and change record exist.
- [ ] Backup manifests, recovery points, and transaction log continuity verified.
- [ ] KMS decryption capability and required permissions/secrets assessed.
- [ ] Network isolation and production side-effect controls are active during test.
- [ ] Sensitive data/test copies have proper permissions, masking/retention/cleanup.
- [ ] Dependency map exists for DB, object store, queue, IdP, DNS, network, CI/artifacts, logging.
- [ ] Runbook includes preconditions, stop conditions, failure handling, and escalations.
- [ ] Exact UTC timestamps recorded for each phase.
- [ ] Recovery point is a verified consistency point, not just file creation time.
- [ ] Restore tools and database engines are compatible with backup formats/versions.
- [ ] Physical, logical, cross-system, and business invariant integrity checks performed.
- [ ] Positive functional tests executed for essential flows.
- [ ] Negative tests executed for IAM, tenant access, networking, and backup permissions.
- [ ] Pending queues, retries, and side effects reconciled.
- [ ] Data classification, encryption, KMS, and certificates verified.
- [ ] Platform/DR security baseline verified, not just service health.
- [ ] Logging/audit/detection canaries reach destinations and trigger right alerts.
- [ ] For cyber recovery, last-known-good and compromised credentials assessed.
- [ ] For cross-region tests, DNS/routes/capacity/quotas/data residency verified.
- [ ] RPO/RTO measured from proper milestones with limitations recorded.
- [ ] Test results distinguish PASS/FAIL/PARTIAL/INCONCLUSIVE/NOT_RUN.
- [ ] Backup/source/test environment/restore artifacts tagged with versions and IDs.
- [ ] Evidence access-protected and free of unnecessary tokens/customer data.
- [ ] Findings have owners, priorities, remediation, and acceptance criteria.
- [ ] Risk exceptions have approvers, expirations, compensating controls, and residual risks.
- [ ] Retest completed before confirming verified fixed.
- [ ] Temporary resources, data, IAM, DNS, and network changes cleaned up/verified.
- [ ] DR runbook and assurance case updated from lessons learned.
- [ ] Schedule or re-evaluation triggers exist when infrastructure/schemas/keys change.
- [ ] Claims scoped accurately to scenario, scope, time, and test evidence.

## 29. Practical Scenarios and Resolution Guidance

### Scenario A — "Backup succeeded" but application fails to start

Backup jobs complete daily. Upon restoration, the application errors because a database extension is missing on the target server. Can the backup control be considered passing?

**Only copy creation is evidenced; application recoverability fails.** Add dependencies/extensions to the runbook/IaC, test compatibility, re-restore, and verify business functionality. If RTO/RPO is impacted, log a finding and risk.

### Scenario B — Backup timestamp does not equal data timestamp

A backup file was created at 13:59, disruption hit at 14:00, yet transaction logs cover only up to 13:42. Is RPO 1 minute?

**No.** Use the actual recovery consistency point, likely 13:42 here, corresponding to 18 minutes. Against a 15-minute RPO target, this exceeds the target within test scope.

### Scenario C — RTO measured at HTTP 200

The API starts after 20 minutes, but IdP/TLS and audit logs remain broken after 70 minutes. The 60-minute RTO target includes safe business recovery. Can RTO=20 minutes be reported?

**No.** Exit criteria completion was not met at minute 20. Measure when the capability meets mandatory requirements; report API startup time and security recovery separately.

### Scenario D — Cross-region backup uses primary KMS key

The DR region holds data copies, but the primary KMS key is unreachable in a simulated regional outage. Can we decrypt backups by exporting the raw key to a laptop?

**Do not do this, and it is unauthorized.** Design proper KMS/key resilience, identity grants, and approved recovery procedures; protect key material and retest. Placing raw keys on a laptop introduces new risks and violates policy.

### Scenario E — Database restores but objects are missing

Metadata tables are complete, yet some objects do not exist at the storage recovery point. The database engine reports healthy. Can it pass?

**No, if the goal is restoring document accessibility.** Check cross-system consistency, pick an aligned recovery plan/point, and document unrecoverable data.

### Scenario F — User B reads tenant A's documents after restore

The application runs, backups decrypted, and database queries succeed. However, DR IAM/cache policies allow user B to fetch object A. The Restore test achieves availability, while security fails. Conclusion?

**Security recovery FAIL.** Contain, fix authorization/configs, run negative regression tests in the fixed DR environment, and assess impact scope.

### Scenario G — Encrypted backup passes checksum but contains malware

A copy matches its manifest checksum yet was created after an attacker planted persistence. Can it be concluded safe?

**No.** Checksums prove integrity against the manifest, not absence of malware or bad state. Cyber recovery requires timelines, last-known-good assessment, trusted configurations, and monitoring.

### Scenario H — Queue replay sends real emails

Post-restore, workers read messages and send notifications to real customers. The test target was the DR lab. What went wrong?

**Missing isolation/side-effect guardrails.** Mock integrations or block outbound traffic by destination, enforce stop conditions, idempotency, and safe cleanup. Handle the unintended external impact under the incident process.

### Scenario I — One developer is the only person who knows how to restore

An engineer recovers in 25 minutes, but backup on-call staff lack permissions or do not understand KMS steps. Is the runbook ready for response?

**Not yet.** There is a single-person dependency. Build complete runbooks, role-based permissions, and drills executed by other operators in authorized environments.

### Scenario J — Testing production data on an Internet-exposed sandbox

A team copies customer snapshots to a test account for speed, opens inbound SSH, and has no cleanup plan. Is this acceptable because it is just a DR test?

**No.** Restore tests must enforce data privacy, IAM, networking, logging, and test-copy lifecycles. Use isolated environments and approved permissions/safeguards.

### Scenario K — 98% restore success rate

Ninety-eight small backups restore fine, while two critical payment and identity systems remain untested. The dashboard reports 98% success. Is this enough for a business continuity assurance claim?

**No.** Coverage must reflect criticality and dependencies. Easy test denominators do not represent full business capabilities; those two critical systems can be blocking gaps.

### Scenario L — Restoring old IAM resurrects revoked accounts

Restoring configuration from an old snapshot re-enables a previously disabled service account. Is this a violation?

**Potential violation of least privilege and incident containment.** Reconcile against authoritative current identity state and revocation decisions, verify effective permissions, and audit. Never restore access policies blindly.

### Scenario M — DR region lacks auditing

Services run and data consistency passes, yet DR cloud audits/detectors receive no events. Can security assurance PASS?

**Not yet.** If auditing/detection is mandatory, fix logging pipelines and canaries; record FAIL/PARTIAL or CONDITIONAL per risk policy, never full pass.

### Scenario N — PITR missing a log segment

The base backup and recent logs exist, but a middle segment is missing. The tool cannot restore to the target time. Can we skip the segment and still consider point-in-time recovery complete?

**No.** Evaluate log continuity and official engine support. Select another point/copy per plan, calculate actual RPO, file a retention/replication finding, and retest.

### Scenario O — Fast recovery with inconsistent data

DB is at 13:50, storage at 13:40, queue at 13:55. A transaction started at 13:45 has metadata without an object. Should we optimize restore speed first?

**Prioritize fixing the consistency strategy.** Coordinated snapshots, event reconciliation, idempotent recovery, or application repair may be needed; meeting RTO with corrupted data is not successful recovery.

### Scenario P — Restore test closed when ticket says "Done"

A KMS finding is fixed in Terraform, and the reviewer closes the action without running a restore. Is that sufficient?

**No.** Source changes do not prove effective key grants in DR or decryption capability. Retest the recovery path and preserve evidence.

### Scenario Q — No cleanup after restore

Test snapshots and temporary IAM roles linger for months, holding sensitive data. What should change?

Require cleanup runbooks, expirations, owners, inventories, and verification evidence. Restore tests themselves must include **security acceptance criteria for cleanup**, not just restoration.

### Scenario R — Passing staging test reused for production after migration

A restore test passed in staging 6 months ago. Production just upgraded database versions and switched cloud accounts, yet recovery readiness is still claimed. Valid?

**Not automatically.** Evidence ceases to be representative when dependencies/configs change. Perform a change-impact assessment and run a restore test matching current versions/scope.

### Scenario S — Per-tenant object restore impacts other tenants

A restore for tenant A overwrites a shared index serving all tenants. A's data looks right; B breaks. Lesson?

Assess **multi-tenant dependencies and restore isolation**, avoiding uncontrolled merges into shared resources; maintain backups/rollbacks and tests for non-target tenants.

### Scenario T — No incidents post-test, so DR is deemed guaranteed

One month after a successful test, zero incidents occurred. The team claims recovery controls guarantee resilience against all disasters. Correct?

**No.** One test proves a scenario within its scope and point in time. Coverage, controlled re-tests, drift monitoring, and scenario expansion per threat model are required.

## 30. Summary

A **Restore test** is the activity proving that **backups and recovery plans truly bring a system back to a secure operating state, with consistent data and within committed targets in a defined scope**. It must go beyond green backup dashboards or a restore command completing: measure **RPO/RTO**, verify **database/object/queue consistency**, enforce **business invariants**, validate **IAM, networking, TLS, KMS, secrets, auditing, and tenant isolation**, and control the risks of the test environment itself.

In **SECURITY_SECURITY_ASSURANCE**, Restore test results form evidence for the assurance case: BIA/risk objectives, approved plans and authorizations, proven recovery points, timestamps, execution logs, positive/negative tests, findings, remediation, and retests. Every conclusion must **state environment, components, versions, test conditions, and limitations**; missing evidence or a failed mandatory control must never be turned into a PASS.

A mature disaster recovery program maintains executable runbooks, threat-model-aligned backup/key isolation, change- and risk-driven testing, exception governance, and drills for scenarios where backups may be corrupted or untrustworthy. Restores are not only for disaster day; they are a capability that must be **continuously verified and maintained**.

**Restore tests establish justified confidence only when the organization can prove not merely "we got data back," but "we got the right data back, from the right point in time, within the right permission boundaries, with active security controls, and with tested operational capability."**
