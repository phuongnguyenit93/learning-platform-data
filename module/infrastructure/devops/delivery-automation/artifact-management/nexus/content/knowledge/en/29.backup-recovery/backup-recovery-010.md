# Conducting Restore Drills and Recording Verification Evidence

## 1. Objectives and Context

Backups have operational value only when an organization proves it can restore data and return the service to a usable state. A job reporting success or a snapshot visible in a storage console does not prove Nexus Repository can start, read metadata, retrieve artifacts, and serve developers/CI after an incident.

A restore drill is a planned activity testing part or all of the recovery workflow under controlled conditions. Outcomes must provide evidence answering:
- Can the right recovery point be located and the backup read?
- Do database metadata and blob stores restore consistently?
- Does Nexus start, open repositories, and serve clients?
- Do downloaded artifacts match published bytes and digests?
- Do actual RPO/RTO meet targets?
- Are required credentials, certificates, roles, networks, and automation available?
- Can on-call staff execute the runbook when the primary operator is absent?

This lesson guides designing restore drills for Sonatype Nexus Repository—from preparation, provisioning an isolated environment, restoring metadata/blobs/config, functional testing, and measuring RPO/RTO to archiving evidence and tracking remediation actions.

**Scope:** Exact order, tooling, and restoration steps depend on Nexus version/edition, database architecture, blob store backend, and deployment infrastructure. Follow supported backup/restore documentation for your exact version. Environment names and schemas below are orchestration examples, not replacements for official procedures. Never test restores by overwriting production or letting two Nexus instances write to the same database/blob store.

## 2. What Does a Restore Drill Verify?

Verify across multiple layers rather than merely confirming the restore process exited:

| Layer | Question | Evidence |
| --- | --- | --- |
| Backup readability | Does the backup exist, read cleanly, and decrypt? | Backup ID, checksums/integrity, key access |
| Recovery consistency | Do DB and blob stores share the same recovery point? | Backup manifest, timestamps, inventory |
| Infrastructure | Are hosts, volumes, networks, DNS, and storage ready? | Provisioning logs, health checks |
| Application | Does Nexus start and stabilize health? | Startup logs, health endpoints/UI |
| Repository | Are repositories, formats, group memberships, and permissions right? | Repository inventory, test identities |
| Artifact integrity | Do downloaded files/images match known digests? | Download results, SHA-256/manifest digests |
| Consumer workflow | Do Maven/npm/NuGet/Docker/Raw work? | Client logs, smoke-test outputs |
| Security | Do TLS, identities, roles, and secret references operate? | Certificate/role checks |
| Recovery objectives | Are RPO/RTO within targets? | Timeline, measured RPO/RTO |
| Operational readiness | Can on-call engineers execute the runbook? | Checklists, approvers, action logs |

A restore drill proves recovery capability at the time of the drill; it does not guarantee every future scenario will succeed. Document limits regarding scale, failure domains, versions, and tested scope.

## 3. Classifying Drill Types

| Drill Type | Contents | Objective |
| --- | --- | --- |
| Backup integrity check | Read manifest, verify checksums, decrypt samples | Detect corrupted backups or missing keys |
| Single-artifact recovery | Retrieve an artifact from backup/retention source | Verify paths, metadata, and bytes |
| Component/repository recovery | Restore supported repository/dataset scope | Verify component/asset relationships |
| Full isolated restore | Restore Nexus into an independent environment | End-to-end verification |
| Infrastructure snapshot rollback | Spin up volumes/VMs from coordinated snapshots | Verify infrastructure rollback |
| Replica failover | Fail over to standby site/replica | Verify lag and availability |
| Tabletop exercise | Simulate decisions, assignments, and escalation | Test runbooks/communications |
| Ransomware/deletion scenario | Select a clean historical recovery point | Test vault permissions and recovery |

Snapshot rollbacks and replica failovers serve distinct goals; do not label them full independent-backup restores unless reading from an independent backup vault. Tabletop exercises test decisions/processes and do not replace technical verification.

### 3.1. Frequency

Frequency depends on RPO/RTO, criticality, infrastructure changes, and policy. Examples: verify manifests/checksums on every backup or short schedule; drill artifact/repository recovery quarterly; run full isolated restores per organizational cadence; run tabletops after major changes; and rehearse after Nexus/DB/blob backend upgrades or migrations. These milestones are illustrative and must be assigned owners and next drill dates.

## 4. Defining Scope and Success Criteria

Before the drill, establish:
- Nexus instance, version/edition, and deployment topology.
- Repositories/formats to verify.
- Database engine/version and backup mechanism.
- Blob store type, location, and backup/replication method.
- Application configuration, certificate/key references, and identity integrations.
- Selected recovery point.
- Artifacts/operations required post-restore.
- RPO/RTO and acceptable thresholds.
- Drill lead, approvers, and observers.

Deliberately select sample artifacts:
- Maven release including POM, JAR, and classifiers if present.
- npm package tarball and version metadata.
- NuGet package with source/version.
- Docker/OCI manifest/index and platform image.
- Raw release bundle, SBOM, signature, and checksum.
- Critical proxy-cached dependencies if build reproducibility needs checking.

Build a pre-drill inventory from release manifests or trusted inventory sources. Record coordinates/paths/digests, repositories, and owners. Do not pick only the easiest artifacts to download.

### 4.1. Pass/Fail Criteria Must Be Measurable

Example criteria:
- Recovery point identified and manifest valid.
- DB and blob sets belong to the same recovery procedure/recovery point per Nexus docs.
- Nexus starts within the allotted time with no critical consistency errors.
- Mandatory repositories appear.
- Sample artifacts download cleanly and digests match independent baselines.
- Read/write tests run strictly on test repositories using restricted identities.
- TLS/auth/roles and consumer smoke tests pass.
- Measured RPO/RTO do not exceed objectives.
- Evidence pack is complete and contains no secrets.

Criteria like "Nexus looks okay" are insufficient to mark a pass.

## 5. Pre-Drill Preparation

### 5.1. Create Change and Drill Records

Open a change/drill record containing objectives, scope, date/time/timezone, service owner, drill lead, DB/storage operator, security observer, approver, Nexus/DB/blob versions, target RPO/RTO, backup ID, recovery point, restore environment, test cases, stop conditions, and rollback plan.

### 5.2. Inspect the Backup Set

Before provisioning infrastructure:
1. Select a recovery point matching the scenario.
2. Verify the database backup can be read/decrypted.
3. Verify blob store backups/snapshots/object versions are complete.
4. Check configs, certificates/keystores, and secret references.
5. Check Nexus version/upgrade path compatibility.
6. Cross-check backup manifests and integrity checks.
7. Confirm destination accounts/roles remain accessible.
8. Confirm retention/immutability was not unexpectedly altered.

Never record credentials, private keys, or tokens in the evidence pack. Record references, key IDs, or secret versions per authorized inventory.

### 5.3. Provision an Isolated Environment

Build a restore environment separated from production:
- Dedicated hosts/VMs/containers and storage.
- Dedicated database instance.
- Dedicated blob store destination or read-only source per procedure.
- Internal DNS/hostname receiving no production consumer traffic.
- Firewall preventing the restore instance from hitting real publish endpoints.
- Appropriate TLS certificates/test CA.
- Least-privilege secrets/test identities.
- Sufficient capacity to restore and run tests.
- Observable monitoring/logging.

Do not let the test instance send webhooks/emails, trigger unintended integrations, or publish artifacts to production. Block egress to sensitive endpoints unless required.

## 6. Selecting a Recovery Point and Measuring RPO

RPO is the acceptable amount of data loss, typically expressed as the time between a simulated incident and the restored recovery point.

Record:
- T0: simulated incident timestamp.
- Tbackup: timestamp of the selected recovery point.
- Tlast: independently verified timestamp of the last successful write before T0.
- Most critical publish/repository changes potentially lost.

RPO can be estimated as `T0 − Tbackup`, though database/blob store consistency must be factored in. If backup metadata and blob stores have mismatched recovery points, you cannot simply cite the newer timestamp to claim RPO.

```text
Incident simulation (T0):       10:00
Selected coordinated backup:    09:30
Expected RPO:                   <= 60 minutes
Estimated data gap:             30 minutes
```

Values are illustrative only. Verify that artifacts published near Tbackup exist in the restore with accurate digests. Document what data could be lost, not just minute counts.

## 7. Executing the Restore per Supported Procedures

The steps below represent a high-level orchestration flow. Exact ordering follows Nexus version, database engine, and blob store backend:

1. Freeze scope and confirm target environment isolation.
2. Record backup ID, recovery point, and checksum/integrity results.
3. Provision compatible database/storage.
4. Restore the database per supported procedures.
5. Restore or attach blob stores per backend/Nexus procedures.
6. Restore Nexus configuration and references to secrets/certificates/keys.
7. Verify filesystem ownership/permissions, DB connectivity, and storage access.
8. Start Nexus in the documented sequence.
9. Wait for startup/health to stabilize and record timestamps.
10. Inspect error logs, task states, and repository inventory.
11. Do not route traffic before smoke tests and approvers pass.

Never copy live database files as regular files, attach a source blob store to two writers, or manually edit DB/blobs if the restore reports inconsistencies.

### 7.1. Timeline for Measuring RTO

| Milestone | Timestamp | Duration |
| --- | --- | --- |
| Incident/drill start | T0 | 0 |
| Decision/approval | T1 | T1 − T0 |
| Infrastructure ready | T2 | T2 − T1 |
| Database restore complete | T3 | T3 − T2 |
| Blob restore/attach complete | T4 | T4 − T3 |
| Nexus startup healthy | T5 | T5 − T4 |
| Repository/artifact tests pass | T6 | T6 − T5 |
| Service declared recoverable | T7 | T7 − T0 |

Actual RTO typically runs from incident/drill start per organizational definition until the service returns to the agreed functional level—not merely until the Nexus process transitions to running.

Separate wait times for approval, provisioning, data transfer, startup, and validation. This highlights which stages can be automated or pre-staged.

## 8. Post-Restore Verification

### 8.1. Database and Nexus Health

Inspect Nexus startup logs and health status, DB connectivity/health via supported tools, repository count/configuration, sample component/asset inventory, task scheduler/history, and migration/consistency errors. Confirm no other node is concurrently writing to recovery storage.

Do not query internal tables or run ad hoc repair SQL to force green results. Errors must be handled via vendor-supported recovery procedures.

### 8.2. Blob Stores and Artifact Bytes

Verify:
- Blob stores connected with sufficient capacity.
- Repository asset URLs retrievable.
- Artifacts download full bytes rather than HTML login/error pages.
- SHA-256/digests match independent release manifests.
- Docker/OCI manifest/index digests and required layers readable.
- SBOMs, signatures, provenance, and checksum sidecars remain linked to artifacts.
- No missing blobs or metadata reference errors.

Pick old/new, large/small samples across multiple formats. One Raw file downloading does not prove Maven metadata or Docker manifests are intact.

### 8.3. Consumer Smoke Tests

Use test identities/runners:
- Maven: resolve exact coordinates/POM/JAR.
- npm: fetch exact package version and verify integrity.
- NuGet: restore exact version from feed.
- Docker/OCI: log in, pull exact digest, and inspect manifest.
- Raw: download full path and verify checksum.

Do not publish production versions during a drill. If testing writes, use a dedicated hosted test repository/path and clean up after recording evidence. Verify read credentials cannot write if mandated by policy.

## 9. Security and Operational Verification

A restore may start cleanly yet lack or misconfigure security controls. Check TLS endpoints/certificate chains/hostnames/truststores, authentication realms/identity providers, roles/privileges/service accounts, secret references/credential providers, firewalls/proxies/DNS/egress, admin break-glass accounts, audit logs, task schedules, monitoring, and alert routing.

Never copy production credentials into evidence. For isolated drills, prefer dedicated test secrets. If production secret references must be verified, follow controlled procedures without displaying actual values.

## 10. Distinguishing Drills for Snapshots, Replication, and Independent Backups

| Mechanism | Required Drill | Do Not Infer |
| --- | --- | --- |
| Infrastructure snapshot | Attach/restore snapshot into a fresh environment, verify consistency | Does not prove an independent backup vault |
| Replication | Fail over, measure lag, verify data post-switchover | Does not prove recovering state prior to deletion/corruption |
| Independent backup | Restore from separate vault/account into isolated environment | Does not prove replica failover meets SLA |
| File/object versioning | Select older version, restore object, and check hash | Does not automatically prove DB/blob sets align |

Record exact recovery points, accounts/storage domains, permissions, and objectives. Do not merge distinct drill types into a single generic "backup tested" status.

## 11. Evidence Pack to Archive

Each drill produces a structured evidence pack stored in a controlled repository:

| Evidence | Minimum Contents |
| --- | --- |
| Drill record | ID, scope, owner, date/time, scenario |
| Backup manifest | Backup ID, Nexus/DB/blob versions, recovery point, destination reference |
| Integrity report | Checksum/signature/immutability checks and outcomes |
| Timeline | Step-by-step timestamps, durations, measured RPO/RTO |
| Environment record | Restore target, network isolation, capacity, config version |
| Restore logs | Redacted tool outputs, Nexus startup/task logs |
| Repository inventory | Sample repositories/formats/components before and after |
| Artifact verification | Expected vs. actual coordinates/paths/digests |
| Client test reports | Maven/npm/NuGet/Docker/Raw smoke-test results |
| Security checks | TLS, auth, roles, secret references, and access evidence |
| Issues/actions | Pass/fail, blockers, owners, due dates, retests |
| Approval | Technical owner, drill lead, and sign-off |

Evidence requires synchronized timestamps, request/job IDs, and links to original logs per access policy. Redact passwords, tokens, cookies, private keys, PII, and unnecessary internal data.

### 11.1. Sample Evidence Record

```yaml
drill:
  id: nexus-restore-drill-2026-11-30-01
  scenario: independent-backup-full-restore
  started_at: "2026-11-30T02:00:00Z"
  completed_at: "2026-11-30T05:15:00Z"
  nexus_version: "recorded-version"
  database_version: "recorded-version"
  blob_backend: "recorded-backend"
  recovery_point: "2026-11-30T01:30:00Z"
  measured_rpo_minutes: 30
  measured_rto_minutes: 195
  results:
    database_health: PASS
    blob_access: PASS
    repository_inventory: PASS
    artifact_digest_checks: PASS
    client_smoke_tests: PASS
    security_checks: PASS
  evidence:
    manifest: "controlled-evidence-store/ref"
    logs: "controlled-evidence-store/ref"
  open_actions: []
  approved_by: "service-owner"
```

This schema is an internal example, not a Nexus standard format. Timestamps, versions, digests, and results must come from the actual drill; never report illustrative values.

### 11.2. Integrity Evidence

For every sample artifact, save exact coordinates/paths/image digests, source repository, expected checksum and independent source, actual post-restore checksum, hash algorithm, comparison result, tool/version, and test timestamp/executor.

Saving hash tool output alone without an independent baseline is insufficient to prove artifact accuracy.

## 12. Pass, Fail, and Stop Conditions

### 12.1. Pass

A drill passes only when every mandatory criterion within scope succeeds, evidence is complete, measured RPO/RTO meet objectives, and the technical owner signs off.

A partial pass is possible if a layer outside scope was omitted; document it clearly without extrapolating to full recovery capability.

### 12.2. Fail

Fail examples:
- Backup cannot be read/decrypted.
- DB and blobs fail to match recovery points.
- Nexus fails to start or repository metadata is broken.
- Artifacts missing or digests mismatch.
- Clients fail to restore/pull critical formats.
- TLS/auth/roles block consumer usage.
- RPO/RTO exceed targets.
- Evidence lacks timestamps/backup IDs or leaks secrets.
- Critical steps cannot execute when the primary operator is absent.

Never turn a fail into a pass by dropping test cases after observing errors. Log defects/actions and schedule a retest.

### 12.3. Stop Conditions

Halt the drill if the restore target risks routing production traffic; the restore process attempts to write to production DB/blobs; two writers could modify storage simultaneously; backup integrity/keys cannot be verified; sensitive data appears in an unapproved environment; test resource/network usage threatens production; or valid sources/recovery points/permissions cannot be established.

Stop, isolate, and document the situation before proceeding with another recovery point or plan.

## 13. Sample Drill Scenarios

### 13.1. Accidental Release Deletion

Simulate a deleted release component in a test repository:
1. Identify exact coordinates/path/digest.
2. Choose a recovery point prior to deletion.
3. Restore in an isolated environment or use a supported recovery method.
4. Verify metadata, assets, and checksums.
5. Check consumer resolve/downloads.
6. Record RPO/RTO and evidence.

Never delete a real release to stage the scenario.

### 13.2. Blob Store Unavailable

Simulate an unavailable test storage endpoint/credential or use a sandbox:
- Check alerts and health signals.
- Select snapshot/replica/independent backup per objective.
- Recover blob contents to a dedicated target.
- Verify object/asset reads and digests.
- Record capacity/network constraints.

Never disconnect production storage for a drill without an approved change.

### 13.3. Site Outage

Simulate site loss by restoring backups to a recovery site/sandbox:
- Provision networking/DNS/storage.
- Restore database and blob stores at the same recovery point.
- Start Nexus.
- Run smoke tests and measure durations.
- Verify consumer endpoints and certificates.
- Record missing manual dependencies.

If restoring strictly within the same region/account, do not claim cross-region DR has been proven.

### 13.4. Ransomware or Backup Deletion

Use a tabletop or dedicated lab to test:
- Production credentials lack permission to delete the immutable vault.
- Recovery operators access backups using a separate identity.
- Select a pre-corruption recovery point.
- Verify keys/manifests and artifact digests.
- Audit retention overrides and deletion events.

Never simulate ransomware with live malware in real systems. The goal is testing access boundaries and recovery procedures.

## 14. Drill Environment Cleanup and Data Protection

At the end of the drill:
1. Block client/test traffic and confirm no active restore operations remain.
2. Revoke test credentials/tokens per procedure.
3. Remove obsolete DNS/temporary routes and firewall rules.
4. Retain environment snapshots/evidence only if allowed by policy.
5. Delete restored data per approvals and data-handling policies.
6. Protect evidence/logs under separate retention.
7. Ensure no secrets/test artifacts linger in workspaces/caches.
8. Confirm production remained untouched.
9. Close the change/drill record after sign-off.

Never delete backup sources after a successful drill. Never leave unmanaged restored environments containing production data running longer than necessary.

## 15. Lessons Learned and Continuous Improvement

After the drill, review with operators, owners, security, and consumer representatives:
- Which step consumed the most time?
- Was there a single-person or single-credential dependency?
- Did the backup manifest suffice to pick the exact set?
- Was DB/blob consistency hard to verify?
- Did restore scripts/runbooks miss steps?
- Did any artifact digests lack baselines?
- Did consumer tests miss any format?
- Are RPO/RTO feasible as data grows?
- Do alerts catch stale/failed backups?
- Is evidence usable for auditors/reviewers?

Every finding requires concrete action, an owner, a due date, priority, and retest criteria. Examples: automating manifest generation; adding checksum inventories; separating vault identities from Nexus admins; standardizing DNS/certificate recovery; benchmarking blob restore throughput; adding image digest verification; reducing manual steps; and adjusting RPO/RTO or capacity when evidence reveals unrealistic targets.

## 16. Troubleshooting

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Backup exists but cannot be opened | Corrupted object, missing key, wrong vault permissions | Integrity report, KMS/key reference, access logs |
| Nexus starts but repositories are missing | DB/config/restore version mismatch | Repository inventory, startup logs |
| Repository shows components but downloads fail | Missing or unsynced blob content | Blob health, references, digests |
| Downloads succeed but checksums differ | Wrong recovery point, overwrite, or corruption | Independent baseline, manifest, source |
| Restore exceeds RTO | Data volume, slow network/storage throughput, slow provisioning | Stage-by-stage timeline, benchmarks |
| RPO exceeds target | Backup cadence/replication lag falls short | Recovery points and publish evidence |
| Maven/npm/NuGet client 401 | Missing realm, secret reference, or role | Test identities, auth config, audits |
| Docker pull fails | Missing connector, token realm, or manifest/layers | Endpoints, challenges, digests, storage |
| TLS handshake fails | Wrong certificate/SAN/truststore/DNS | Chains, hostnames, expiry, time sync |
| Restore task aborts mid-run | Capacity, I/O, permissions, or wrong procedure | Tool/Nexus/DB/storage logs |
| Metadata present but SBOM/signatures missing | Backup scope omitted companion assets | Backup manifests and repository inventory |
| Restore environment calls production | Unisolated routes/credentials | Stop drill, firewall/DNS/secret mappings |

### 16.1. Runbook When a Drill Fails

1. Mark status as failed and preserve redacted evidence.
2. Halt traffic and isolate the target.
3. Record step, timestamp, error, and recovery point.
4. Classify failure: backup read, DB, blob, application, security, or client.
5. Inspect backup manifests and consistency before retrying.
6. Select another recovery point if justified; never alter expected checksums.
7. Reference vendor-supported recovery procedures.
8. Create remediation actions with owners/due dates and retest scope.
9. Never mark full restore capability as passing while critical blockers remain.
10. Notify service owner/incident lead per escalation.

## 17. Restore Drill Acceptance Checklist

- [ ] Drill ID, scenario, scope, owner, approver, and change record exist.
- [ ] Nexus/DB/blob backend versions and topology recorded.
- [ ] Backup ID, recovery point, integrity, and key access verified.
- [ ] Restore environment isolated; never writes to production.
- [ ] DB and blob stores restored per supported procedures and matching recovery points.
- [ ] Config, identity, TLS, secret references, and storage access operational.
- [ ] Nexus startup/health and repository inventory pass.
- [ ] Sample Maven/npm/NuGet/Docker/Raw artifacts download within scope.
- [ ] Checksums/digests compared against independent baselines and match.
- [ ] Consumer smoke tests completed with restricted identities.
- [ ] Read/write permissions and security checks pass.
- [ ] RPO/RTO measured from actual timelines.
- [ ] Evidence pack includes manifests, logs, results, approvals, and redactions.
- [ ] Pass/fail/partial-pass uses clear criteria and owner sign-off.
- [ ] Target/test credentials/routes cleaned up.
- [ ] Findings have owners, due dates, and retest plans.
- [ ] Next drill date scheduled per policy.

## 18. Conclusion

Restore drills turn backups into verifiable evidence. A sound drill picks a clear recovery point, builds an isolated environment, restores the database and blob stores per Nexus-supported procedures, starts the service, checks repositories/clients, and verifies artifact digests against independent baselines. RPO/RTO must be measured against real timelines, not inferred solely from configs or data copy speeds.

Archive an evidence pack containing backup manifests, versions, recovery points, redacted logs, health/client/integrity results, timelines, approvals, and remediation actions. Clearly distinguish drills for snapshots, replica failovers, and independent-backup restores; each proves a different capability. When drills repeat regularly, gaps are tracked through retesting, and runbooks stay updated, operations teams gain proof that Nexus can recover when real incidents strike.
