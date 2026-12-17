# Retaining Versions for Investigation and Recovery

Registries and artifact stores are not merely places to pull the latest image or package. They also serve as evidence repositories establishing which software was built, verified, released, and deployed at a given point in time. During security incidents, release defects, or rollbacks, teams must locate the exact prior artifact along with its digest, provenance, SBOM, signatures, verification results, and deployment history. If tags are overwritten, old artifacts are purged prematurely, or metadata is lost, an organization may be unable to identify running contents or restore a known-good state.

Within **DEVSECOPS_PIPELINE_SECURITY**, organizations must establish a policy for **retaining versions for investigation and recovery**. The policy defines which artifact types and evidence must be kept, retention periods, protection against tampering or deletion, access controls, backups/replication, legal hold or incident hold workflows, and recovery testing. Controlled retention supports historical investigation and accurate version restoration while avoiding indefinite storage of purposeless data.

## 1. Why Retain Multiple Versions?

Keeping only the latest version is insufficient for DevSecOps operations. Common requirements include:

- **Incident investigation:** identifying which digest was deployed during a compromise or failure window.
- **Before-and-after comparison:** comparing artifacts, SBOMs, provenance, configurations, and dependencies across releases.
- **Rollback:** restoring a tested, known-good artifact when a new release causes failures.
- **Environment reproduction:** redeploying an older release to verify bugs, reproduce incidents, or run regression tests.
- **Audit compliance:** proving who released, which content was approved, which security gates ran, and which artifact was used.
- **New vulnerability analysis:** finding all historical artifacts containing a package or image affected by a newly disclosed advisory.
- **Supply-chain forensics:** preserving suspect artifacts, logs, and evidence for analysis without altering originals.

Retaining an artifact does not mean every version remains eligible for deployment. Registries must distinguish between artifacts permitted for use, artifacts retained solely for investigation, and artifacts revoked or blocked from deployment.

## 2. Identifying What Must Be Retained

Retention policies must cover both artifacts and their supporting evidence. Keeping an image/package while deleting provenance or deployment records leaves you with bytes whose origin and usage cannot be established.

| Category | Content to Retain | Purpose |
|---|---|---|
| Release artifacts | Images, packages, binaries, archives, and immutable digests | Rollback, comparison, and redeployment |
| Key intermediate artifacts | Build outputs, signed packages, deployment bundles per policy | Investigating build errors or handoff chains |
| Source and dependencies | Commit SHAs, lockfiles, SBOMs, dependency manifests, base image/digests | Tracing components and reproducing inputs |
| Provenance and signatures | Attestations, signatures, certificate chains, trust metadata | Verifying builder and artifact origin |
| Verification results | Test, scan, policy gate, exception, and approval records | Proving release eligibility at the time |
| Registry metadata | Repository, version/tag, digest, publisher, publish timestamp, promotion history | Discovery and lifecycle auditing |
| Deployment metadata | Deployed digest, environment, workflow, deployer, approver, rollout outcome | Identifying running versions or rollback targets |
| Related logs | CI run/job, registry audit, signing, identity, and access logs | Investigating anomalous actions and access |

Not every log file or cache needs the same retention as release artifacts. Classify by investigative value, legal/audit mandates, cost, and sensitivity. Never retain credentials, tokens, or secrets in records; if secrets are found in artifacts/logs, treat them as leakage incidents and handle under separate policy.

## 3. Classifying Artifacts and Setting Retention Periods

Retention durations should reflect criticality, potential blast radius, and operational obligations. A production image typically requires longer retention than a pull request test build; a suspect artifact may need retention until the incident closes and related obligations end.

| Type | Example | Setting Retention |
|---|---|---|
| Production artifacts | Images/packages released to customers | Aligned with support lifecycle, rollback, contracts, and audit mandates |
| Release candidates/staging | Builds that passed tests pending release | Kept long enough for evaluation, comparison, and completing promotion |
| Internal build artifacts | Unreleased binaries/test packages | Shorter duration, unless serving as evidence or reproduction inputs |
| Pull request artifacts | Builds from contributor branches or forks | Short duration, restricted read access, never confused with releases |
| Revoked/suspected-compromise artifacts | Images/packages with alerts or incident evidence | Isolated and kept under incident hold; blocked from deployment pending decision |
| Release evidence | SBOMs, provenance, signatures, approvals, deployment records | Retained at least as long as the artifact and investigation/audit windows |

Define explicit periods, responsible owners, and expiration handling for each class. Avoid vague rules like "keep long enough." Durations must align with contracts, internal policies, legal obligations, and data protection regulations where the organization operates.

## 4. Preserving Immutable Identifiers and Version History

Tags and version labels help humans but can move. For auditable retention:

- Use content digests as the primary identifier for images, packages, or binaries.
- Enable immutable tags or repository policies blocking overwrites of released versions where supported.
- Never reuse released tags for new content.
- Record mappings among version names, tags, digests, and the producing build run.
- Retain copy/promotion history across registries, including source and destination digests.
- If formats or manifests change during copying, store transformation relationships and fresh verification evidence.
- Never store only a tag pointing to an artifact; ensure digest-addressed content remains retrievable throughout the retention period.

An immutable tag in a registry does not replace backups. Artifacts can still be deleted by admin accounts, retention bugs, or infrastructure failures. Control both delete permissions and content recoverability.

## 5. Protecting Against Unauthorized Modification and Deletion

Artifacts and investigative evidence must be protected even from accounts holding build or publish rights. If a release job can delete old artifacts, alter provenance, or edit logs, the evidence chain can be broken.

Apply these controls:

- Separate upload, overwrite, delete, promote, retention administration, and registry administration rights.
- Restrict build jobs to writing only to designated repositories or namespaces; deny rights to delete historical artifacts.
- Use immutable repositories, retention locks, or WORM storage where appropriate.
- Require dual approval or ticketing workflows to delete production artifacts and evidence.
- Log audits for publish, copy, tag update, delete, policy change, and access events.
- Store audit logs in a separate system restricting monitored workloads from editing or deleting them.
- Protect signing keys, trust roots, and verification metadata independently from the artifact registry.
- Synchronize clocks across CI, registries, identity providers, and audit systems.

WORM/immutability must be configured with appropriate durations and exception workflows. Setting retention locks too short risks purging evidence before investigations finish; setting them overly long without clear legal hold/expiration controls can retain data beyond necessity.

## 6. Retaining Provenance, SBOMs, and Security Gate Results Alongside Artifacts

An artifact can keep its digest intact while losing evidence showing how it was produced. When retaining artifacts, persistently retain or link corresponding evidence:

- Provenance/attestations whose subject points to the exact digest.
- SBOM matching the exact artifact version and format.
- Artifact signatures and materials needed for later verification.
- Vulnerability, malware, license, secret, and policy gate results.
- Workflow run ID/attempt, commit SHA, builder identity, and build environment.
- Release approvals, time-bound exceptions, and deployment records.

If the registry supports OCI referrers, artifact metadata, or attestation links, verify that linked objects are copied and retained alongside the artifact. Otherwise, store them in a dedicated evidence repository mapped by immutable digest. Never assume deleting an image automatically deletes or preserves attestations; verify actual registry behavior.

A scan result captures status at scan time, not a permanent guarantee that an artifact has no vulnerabilities. Retain scan date, scanner version, policy, and outcomes so artifacts can be re-evaluated when new advisories emerge.

## 7. Protecting Logs and Investigative Records

Logs identify who downloaded, published, altered, deleted, or deployed an artifact. Retain enough detail to correlate events without logging secrets.

Key fields:

- Actor/workload identity and repository/project.
- Action, resource, affected digest, tag, or version.
- Source/destination registry and environment.
- Workflow run ID, job/attempt, commit, and release reference.
- UTC timestamp, outcome, request/correlation ID, and access source per policy.
- Changes to permissions, policies, retention, or registry configuration.
- Approver, ticket, and reason for privileged actions.

Never log tokens, passwords, private keys, authentication headers, or secret values. Restrict read access to logs because they may reveal internal repository names, infrastructure structure, or personal data. If logs can be altered by registry accounts, ship audit copies to an independent system with separate write permissions.

## 8. Incident Holds and Legal Holds

Routine retention can automatically purge artifacts upon expiration. During incidents or legal mandates, you need a mechanism to pause deletion for the exact affected dataset.

### Incident Hold

An incident hold applies during security investigations, suspected compromises, critical release defects, or evidence preservation. A hold record should specify:

- Incident ID, incident commander/owner, and timeframe.
- Affected artifact digests, repositories, versions, registries, and environments.
- Provenance, SBOMs, signatures, logs, scan results, and deployment records to preserve.
- Copies/caches/replicas that may contain the same artifact.
- Authorized readers, copiers, or hold releasers.
- Conditions and approvers required to lift the hold.

### Legal Hold

Legal holds are applied under direction from legal counsel or authorized authorities. Never guess legal retention periods; record the exact scope and instructions supplied by the authorizing authority. During the hold, suspend lifecycle deletion for scoped data and preserve access history.

### Lifting a Hold

When releasing a hold, verify approval from the incident/legal owner and log the timestamp and executing actor. Artifacts may return to normal retention or be kept longer per decision. Never immediately delete held data if another hold or independent retention mandate still applies.

## 9. Access Control and Separation of Duties

Access to historical artifacts can be just as sensitive as access to current ones. Images and packages may contain internal code, debug symbols, test data, or deprecated configurations. Scope permissions by duty and environment:

- **Build identity:** publishes new artifacts to designated namespaces; cannot delete history.
- **Release manager:** promotes approved digests and manages release metadata within permitted scope.
- **Deployment identity:** reads approved artifacts and deploys to exact environments.
- **Security/incident responder:** reads artifacts, provenance, logs, and scan results for investigation; holds quarantine rights only when authorized.
- **Registry administrator:** manages configuration and lifecycle; deletion or policy changes require auditing and approvals.
- **Auditor:** read-only access to evidence scoped by audit boundaries and window.

Prefer workload identities and short-lived credentials. Never use shared admin accounts for CI jobs. Enforce MFA and privileged access controls for human operators. Periodically review stale principals and vendor/partner access.

## 10. Artifact Backup and Replication

Replication increases availability across regions or registries, but it does not replace backups. Replication can propagate accidental deletions, overwritten tags, or poisoned content to replicas. Backups must support restoration independent of the primary source.

Backup design considerations:

- Back up artifact content by digest, not metadata/tags alone.
- Back up provenance, SBOMs, signatures, registry metadata, policies, and audit records.
- Separate backup write/delete rights from routine publish and registry admin accounts.
- Use immutable or offline/isolated copies where risk warrants.
- Encrypt data in transit and at rest; manage encryption keys separately from registry permissions.
- Maintain copies in separate failure domains or geographic regions per availability targets.
- Verify backup integrity via digests/manifests and periodically test readability.
- Record backup schedules, scopes, outcomes, failures, and accountable owners.

For continuous replication, define acceptable replication lag and handling when replicas lack the latest artifacts or metadata. Never promote from an out-of-sync replica without verifying digests and evidence.

## 11. Testing Recoverability, RPO, and RTO

Backups only hold value when accurate data can be restored within required timeframes. Define:

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time from the latest recovery point.
- **RTO (Recovery Time Objective):** target time to restore service or artifact accessibility.

Set RPO/RTO based on artifact criticality and release workflows. Production registries require stricter targets than build caches or experimental artifacts.

Recovery tests should cover:

1. Select an artifact digest and its corresponding metadata/provenance/SBOM set.
2. Restore into an isolated test registry or store.
3. Recompute digests and verify content is unchanged.
4. Verify signatures, provenance, metadata, and commit/run mappings.
5. Test pulling the artifact by digest and running a simulated deploy/restore workflow.
6. Measure duration, missing data, permission errors, and audit record completeness.
7. Record results, executor, corrective actions, and next test schedule.

Tests should cover scenarios such as losing the primary registry, accidental artifact deletion, metadata loss, or inaccessible verification keys. Never treat a backup job reporting "success" as sufficient verification.

## 12. Recovery and Rollback Procedures

When recovering from a release defect or registry incident:

1. Identify the target environment, service, and point in time to restore.
2. Consult deployment records to identify the previous verified, known-good digest.
3. Verify the artifact remains eligible for use; check advisories, revocation status, and incident holds.
4. Retrieve the artifact from registry/backup by digest—never solely by old tag.
5. Verify checksums, signatures, provenance, SBOM, and storage origin.
6. Check compatibility of runtime config and secret references; never bake old credentials into artifacts.
7. Approve rollback per operational procedure and deploy the selected digest.
8. Verify runtime digest, health checks, functionality, and logs post-recovery.
9. Document justification, approver, before/after digests, outcome, and lessons learned.

Never use rollback to revert to an artifact known to be compromised or carrying an actively exploited vulnerability without an approved risk decision. If prior artifacts are unsafe, select a verified patched release or alternative mitigation.

## 13. Managing Deletion and Expiration

Upon expiration of retention windows, artifacts and metadata should be purged per lifecycle policy. Deletion must be controlled to avoid breaking active evidence or references for live releases.

- Check whether the artifact is referenced by running environments, supported releases, or rollback windows.
- Check incident holds, legal holds, audit requests, and other retention mandates.
- Identify related artifacts, digests, tags, attestations, SBOMs, replicas, backups, and logs.
- Enforce approvals and separate delete permissions from publish permissions.
- Record audit events capturing who deleted, which object, reason, timestamp, and outcome.
- Verify lifecycle deletion does not purge unintended copies or metadata.
- Retain minimal deletion records per policy without keeping secrets or unnecessary data.

If data resides in immutable backups, document actual expiration dates aligned with backup cycles and regulations. Never promise instant erasure across all copies if storage architecture relies on retention locks or periodic snapshots.

## 14. Conceptual Retention Policy Example

```yaml
artifact_retention:
  production_release:
    immutable: true
    retain_for: "defined-by-support-and-audit-policy"
    preserve: [artifact, digest, sbom, provenance, signature, deployment_record]
  pull_request_build:
    immutable: true
    retain_for: "short-lived-review-window"
    preserve: [artifact_digest, workflow_run, scan_summary]
  incident_hold:
    deletion_suspended: true
    scope: "incident-approved-artifacts-and-evidence"
    release_requires: "incident-owner-approval"
  backup:
    independent_failure_domain: true
    integrity_check: required
    restore_test: scheduled
```

This is a descriptive example, not a drop-in schema for a specific registry. Durations must be determined by organizational policies, contracts, and legal mandates. Production systems must implement corresponding retention locks, holds, delete permissions, backups, and restore tests.

## 15. Retention for Investigation and Recovery Checklist

- [ ] Release artifacts are stored by immutable digest; tags are not sole identifiers.
- [ ] An artifact inventory tracks type, owner, criticality, and target environments.
- [ ] Retention durations are defined by support lifecycle, rollback, audit, and legal mandates.
- [ ] Provenance, SBOMs, signatures, scan results, approvals, and deployment records are retained or persistently linked to digests.
- [ ] Production artifacts and evidence are protected from unauthorized overwrite/deletion.
- [ ] Publish, promote, delete, retention admin, and audit rights are separated.
- [ ] Registry/CI audit logs are stored where ordinary workloads cannot alter or delete them.
- [ ] Incident hold and legal hold processes exist with owner, scope, approval, and release workflows.
- [ ] Backups include artifact content and necessary metadata/evidence.
- [ ] Replicas/backups have isolated failure domains and separate write/delete permissions.
- [ ] Digests and signatures are verified after backup/restore.
- [ ] RPO/RTO targets are defined for critical artifact stores.
- [ ] Restore tests verify content, provenance, SBOMs, mappings, and deployability.
- [ ] Rollbacks verify prior artifacts have not been revoked or compromised.
- [ ] Lifecycle deletion checks holds, active releases, and linked copies.
- [ ] All deletions, restorations, holds, and retention changes leave an audit trail.

## 16. Records to Retain for Audits

For each released artifact and retention cycle, maintain:

1. **Inventory:** artifact name/type, version, digest, registry, owner, criticality, and environments used.
2. **Origin evidence:** commit, workflow run, builder identity, provenance, SBOM, signatures, and security gates.
3. **Retention policy:** artifact class, duration, expiration date, exceptions, and approver.
4. **Access/audit:** principals, permissions, publish/copy/promote/delete events, policy changes, and log access.
5. **Holds:** incident/legal ID, scoped artifacts/evidence, owner, start/end dates, and approvals.
6. **Backup/replication:** locations, timestamps, manifest digests, status, encryption, and failure domains.
7. **Restore/rollback:** restored artifact, verified digest, measured RPO/RTO, deployment outcome, and approver.
8. **Deletion:** target object, reason, hold checks, approver, timestamp, and deletion outcome.

Re-review whenever changing registries, backup systems, retention locks, product support windows, or legal obligations. Retention succeeds when artifacts and evidence remain verifiable, retrievable, and recoverable for as long as needed, while modification/deletion rights remain controlled and every exception has an accountable owner.
