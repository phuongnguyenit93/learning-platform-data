# Retention Periods Aligned with Investigations and Organizational Requirements

In the `DEVSECOPS_PIPELINE_SECURITY` module, logs and evidence help organizations identify which code ran, who granted or used permissions, which artifacts were built, which checks passed, and what content was deployed. This data is useful only if it still exists, remains retrievable, and maintains integrity when an investigation is needed. If deleted too early, teams may be unable to determine compromise scope or prove release decisions. If all data is retained indefinitely, storage costs, exposure risk, and data protection obligations rise.

Retention periods must be designed around purpose, risk level, legal/contractual requirements, investigative capability, and organizational data policies. No single number fits every log type. CI run logs, cloud audits, runner telemetry, registry events, SBOMs, provenance, approvals, and deployment records each have distinct value and lifecycles. Each category requires an explicit owner, duration, storage method, legal hold conditions, access rights, and deletion procedure.

## 1. Why Retention Is a Security Control

Retention defines how long and how data is kept before expiring or being deleted under policy. In CI/CD, retention is not just for debugging. It underpins supply-chain traceability, incident response, auditing, and proving artifacts were released through controlled workflows.

Keeping logs too briefly can cause problems:

- Alerts surface days later after runner or CI logs have already expired.
- Teams cannot identify the commit, action revision, actor, or runner that built an artifact.
- Teams cannot correlate when credentials were issued, used, and revoked.
- Teams cannot tell which digest a registry tag pointed to at release time.
- Teams cannot prove which artifact digest a security gate evaluated.
- Teams cannot trace which services consumed a suspicious package or image.
- Insufficient evidence remains to investigate unauthorized actions or verify rollbacks.

Keeping data too long also creates risks:

- Logs may contain personal data, source fragments, internal paths, or sensitive details.
- Accidentally logged credentials persist across multiple copies and backups.
- Evidence stores become high-value targets if access permissions are overly broad.
- Storage, indexing, backup, and query costs grow rapidly.
- Aged data loses its original valid purpose yet gets used outside its initial context.
- Fulfilling deletion requests or contractual obligations becomes difficult.

Good retention balances investigative capability with data minimization. Every data class requires a specific purpose and approved duration; never rely on "it might be useful later" as the sole justification for keeping data forever.

## 2. Defining Purpose Before Setting Durations

Do not start by asking "how many days should we keep this?". First determine which decisions or activities the data supports. Different purposes require different durations and levels of granularity.

Common purposes include:

- **Incident investigation:** reconstructing timelines and identifying affected actors, commits, runners, credentials, artifacts, and deployments.
- **Detection and alerting:** analyzing anomalous behavior, correlating events, and spotting unauthorized access.
- **Pipeline auditing:** proving workflows, approvals, security gates, and release policies were enforced.
- **Artifact traceability:** linking digests to sources, builders, materials, signers, and deployments.
- **Operations and troubleshooting:** diagnosing build/test/deploy failures and comparing before/after states.
- **Contractual or regulatory requirements:** satisfying applicable retention timelines, availability, and data controls.
- **Customer support or disputes:** identifying which release was delivered or deployed and its associated decisions.

A log can serve multiple purposes, but a primary purpose and permitted secondary purposes must be established. If a log is retained for investigations, do not automatically expand its use to employee performance tracking or unrelated activities.

## 3. Classifying Logs and Evidence in CI/CD

Log sources vary in structure, sensitivity, and investigative value. Classification enables distinct retention periods instead of applying one TTL system-wide.

| Data group | Examples | Investigative value |
|---|---|---|
| CI orchestration | Workflow runs, jobs, steps, events, actors, refs, approvals, cancel/rerun | Identifies pipeline logic and triggering actors |
| Source control | Commits, PR reviews, branch/tag changes, ruleset audits | Identifies source revisions and approved changes |
| Runner telemetry | Runner IDs, images, processes, lifecycles, networks, cleanups | Identifies execution environments and compromise indicators |
| Identity/IAM | OIDC claims, roles/sessions, token issuance/revocation, IAM/RBAC changes | Identifies granted permissions and principal actions |
| Secret manager | Secret access metadata, key rotations, policy changes | Identifies who accessed secrets and when |
| Dependency/registry | Package downloads, push/pull/delete, tag moves, mirror syncs | Traces package and artifact origins |
| Build records | Source SHAs, workflow revisions, builders, toolchains, materials, invocations | Reconstructs how artifacts were built |
| Security evidence | SAST/SCA/secret/image/IaC scans, test reports, policy outcomes | Proves which checks ran and their outcomes |
| SBOM/provenance/signatures | Component inventories, attestations, signers, certificates, transparency references | Verifies artifact contents and origins |
| Deployment/control plane | Approvals, deployment IDs, resource changes, rollouts, rollbacks | Identifies deployed digests and runtime locations |
| Runtime/security telemetry | Application audits, workloads, networks, admissions, alerts | Determines post-deployment impact |
| Incident/evidence records | Timelines, decision logs, exported evidence, chain of custody | Reconstructs incidents and response decisions |

Not every system emits all these fields. Document which sources are enabled, which are missing, and data limitations. Never treat the absence of logs as proof that an action did not occur.

## 4. Building a Risk-Based Retention Schedule

A retention schedule defines each data type, purpose, owner, duration, storage location, access controls, and expiration action. Schedules should be approved by technical owners and functions responsible for security, privacy, legal, or compliance per organizational structure.

Factors determining retention periods:

- Privilege level of the log-generating system.
- Likelihood of late incident discovery and mean time to detect.
- Severity of impact if investigative data is lost.
- Release cycles, support windows, and artifact lifespans.
- Truly applicable legal, contractual, standard, or customer obligations.
- Ability to store, query, and preserve integrity securely.
- Sensitivity and volume of personal data/secrets that might appear.
- Storage, indexing, backup, and recovery costs.
- Active legal holds or ongoing investigations.

A schedule must specify when retention starts counting. For example, CI logs may count from run completion; audit events from event creation; artifact evidence from release date or end-of-support. Without a defined start milestone, systems may purge data earlier than intended.

## 5. Template Retention Matrix for Organizational Customization

The table below is a design template, not mandatory durations or legal advice. Organizations must populate durations after assessing applicable requirements, risk levels, storage capabilities, and internal approvals.

| Data type | Primary purpose | Retention to define | Typical owner |
|---|---|---|---|
| CI run/job logs | Workflow and build investigation | By repo risk and late-detection likelihood | CI/CD Platform |
| Source/review audits | Tracing commits, PRs, branches/tags | By audit needs and product lifecycle | Repository Platform |
| Runner security logs | Host and process investigation | By privilege level and incident detection window | Runner/Platform Security |
| IAM/OIDC/cloud audits | Tracing sessions and API actions | By identity criticality and audit obligations | IAM/Cloud Security |
| Registry access logs | Tracing packages/artifacts | By artifact lifespan and supply-chain attack detection window | Registry Owner |
| SBOM/provenance/signatures | Verifying artifacts and origins | Tied to artifact lifespan, support, and deployment | Release/Supply-Chain Security |
| Test/scan reports | Proving gate enforcement | Tied to artifact digest and support/release window | Product Security/QA |
| Deployment/approval records | Proving who deployed what, where | By service lifespan and change/audit needs | SRE/Service Owner |
| Runtime security telemetry | Post-deploy impact investigation | By risk level and monitoring purpose | Security Operations |
| Incident evidence | Investigation and post-mortems | By case, legal hold, and incident policy | Incident/Security Owner |

In an actual schedule, every row must also define: exact duration, start milestone, storage class, encryption, immutability settings, access group, legal hold behavior, deletion method, backup handling, and deletion completion proof. If one data type serves multiple purposes with differing durations, designate which is the primary record and which are temporary copies.

## 6. Using Tiered Retention Instead of One Global TTL

Data can be organized into tiers to balance cost and retrievability. Tiers are an operational classification and do not replace a retention schedule.

| Tier | Appropriate data | Suggested storage |
|---|---|---|
| Hot | Recent logs, active alerts, data needing fast queries | Search/index store with restricted access and shorter TTL |
| Warm | Logs queried regularly during investigations or audits | Object storage/analytics store with controlled querying |
| Cold/archive | Infrequently accessed evidence retained per policy | Encrypted archive store, minimal metadata/index, restore process |
| Legal hold/evidence vault | Evidence for open incidents or disputes | Isolated store, tightly restricted access, immutable/versioned with access audits |

When transitioning tiers, do not accidentally strip metadata or sever links between logs, run IDs, artifact digests, and incidents. Verify that archive restore times meet investigative requirements. Data retained on paper/archive yet impossible to recover in time fails operational objectives.

Do not leave all logs in the hot tier merely for query convenience. Conversely, do not archive evidence under active investigation without notifying the incident owner and verifying accessibility.

## 7. Synchronizing Retention Across Related Sources

A source-to-deploy investigation connects multiple sources. If CI logs survive while registry audits are purged, teams cannot confirm which artifact was published. If deployment records expire before provenance, proving which digest was running becomes difficult.

Sources that should align in retention or preserve durable links:

- CI run/job records with workflow revisions and source commits.
- Source control audits with PRs, tags, and commit histories.
- Runner logs with runner images, instance IDs, and job IDs.
- Identity audits with OIDC claims, principals, and session IDs.
- Registry events with artifact digests and producer runs.
- SBOMs/provenance/signatures with artifact digests.
- Security gate evidence with scanner/database/policy versions.
- Approvals and deployment records with digests, environments, and resource IDs.

Raw logs do not all need identical retention periods. However, minimal records must persist long enough to preserve links and verify decisions across the artifact/service lifespan. If raw logs expire sooner, keep a normalized, hashed audit record referencing original provenance per policy.

## 8. Retaining Artifact Evidence Across the Release Lifecycle

An artifact may be released, deployed, supported for years, and later impacted by new advisories. SBOMs, provenance, signatures, and release records must be managed alongside the artifact lifecycle.

For each released artifact, retain:

- Digest and package/image coordinates.
- Source repository, commit SHA, and workflow revision.
- Builder identity, build run ID, and materials/dependency metadata.
- SBOM along with the SBOM's digest.
- Verifiable provenance/attestations and signatures.
- Required test, SAST, SCA, image scan, and policy evidence.
- Approvals, release refs, environments, and deployment records.
- Publish, promote, deploy, deprecate, and end-of-support timestamps.
- Incident/quarantine records if the artifact was ever affected.

Do not store report files solely inside short-TTL CI artifact stores if the product is supported longer. Maintain a durable, access-controlled release evidence store keyed by digest. When an artifact is superseded or reaches end-of-support, keep historical records per schedule; never delete evidence just because a tag is no longer used.

## 9. Retention of CI Logs and Workflow Metadata

CI logs can capture commands, paths, dependency URLs, event inputs, actors, environment names, and sensitive values if workflows misbehave. Store enough to investigate while reducing the risk of logs becoming a secondary secret store.

Design:

- Enable auditing for workflow dispatches, permission changes, environment approvals, runner registrations, and workflow file edits where supported.
- Record run ID, attempt, job ID, actor, event, ref, commit SHA, and workflow revision.
- Record resolved action/reusable workflow SHAs or actual digests.
- Record runner ID/group/image digest and execution durations.
- Record artifact/cache references and producer/consumer links.
- Redact secrets and restrict printing environments or commands holding sensitive data.
- Export critical audits to an independent store if the platform's retention falls short.
- Set TTLs on raw logs and separate retention for normalized release/audit records.

Do not assume a CI provider's default retention meets organizational requirements. Check plan limits, repository settings, organization policies, log types, and export capabilities. Some audit event types have different retention or access rules than ordinary job logs.

## 10. Retention of Runner and Host Telemetry

Runner logs have high value when investigating persistence, credential exposure, or lateral movement. However, ephemeral runners can terminate rapidly and local logs vanish when instances are destroyed.

Forward necessary logs off runners in near real time:

- Runner registration, deregistration, and job assignment.
- Instance/image provisioning, patching, and configuration drift.
- Process/service execution metadata per permitted policy.
- Authentication, privilege escalation, and access to metadata/secret endpoints.
- Network egress, DNS/proxy activity, and connections to registries/control planes.
- Workspace/cache lifecycle and cleanup results.
- Container/VM lifecycle, snapshot references, and termination events.

Do not ship full workspace files or memory dumps into central logs by default. Those can contain proprietary source, secrets, or user data. Perform deep collection only with incident justification and approval workflows. Routine logs should prioritize metadata identifying the runner, job, timing, and behavior.

## 11. Retention of IAM, OIDC, and Secret Access Audits

Identity audits reveal which principal received permissions and called which APIs. This is often critical evidence for scoping compromises.

Events to consider retaining:

- OIDC token issuance/exchange metadata: issuer, audience, subject, repository/workflow/ref claims, and timestamps.
- Assume-role/session creation, session ID, principal, role, and expiry.
- Changes to IAM/RBAC policies, trust relationships, service accounts, and role bindings.
- Secret manager access metadata, secret version accesses, and rotation/revocation events.
- API calls modifying registries, runners, deployments, networks, or identities.
- Failed authorizations and accesses from unusual principals.

Never store bearer tokens, private keys, or plaintext secret values in audits. Retain key IDs, secret version IDs, principals, request IDs, and access metadata. For OIDC, store verified claims per policy and avoid storing full tokens without valid justification. Check cloud provider retention and export critical events centrally if required.

## 12. Retention of Registry, Package, and Artifact Events

Registry logs establish which packages were pushed, pulled, deleted, or retagged. For supply-chain incidents, tag and digest history can matter more than version names.

Retain appropriate metadata:

- Registry/repository/namespace and package coordinates.
- Artifact digest, manifest digest, tag/version, and size.
- Principal/token identity, client, and source network metadata per policy.
- Push, pull, overwrite, delete, retag, replication, and quarantine events.
- Creation, promotion, deprecation, and deletion timestamps.
- Producer run/job ID and provenance reference if integrated.
- Consumer/deployment references where linkable.

Retention must cover the period an artifact may still be in use. If an image still runs in production, tag expiration does not mean evidence can be deleted immediately. Maintain deployment inventories and digest links so you know when an artifact has left the registry yet persists at runtime.

## 13. Retention of Security Scans and Vulnerability Database Context

Scan reports must be paired with tool versions, rulesets, and underlying data. Keeping only a `passed` result without scanner/database context makes it hard to explain later why an artifact was cleared for release.

Each scan evidence item should record:

- Subject: source commit/tree digest, lockfile/SBOM digest, or artifact/image digest.
- Scanner name/version and scan options.
- Rule/policy version and exclusions.
- Vulnerability database timestamp/version or source snapshot.
- Findings, severities, statuses, exceptions, and remediation references.
- Scan timestamp, workflow/run ID, and identity generating the report.
- Report digest/signature or evidence store reference.

Retain original reports and finding histories per schedule. When databases update, generate new evaluation records; never overwrite old reports. This proves decisions made at release time and determines whether older artifacts are affected by newly disclosed advisories.

## 14. Legal Holds and Preservation Holds

A legal hold or preservation hold suspends deletion for a dataset relevant to an investigation, dispute, regulatory inquiry, or approved internal process. It overrides normal deletion schedules within its defined scope.

Procedures must define:

- Who has authority to request and approve holds.
- Scope of data, systems, repositories, identities, artifacts, and timeframes involved.
- Rationale, incident/case ID, and effective start date.
- Copies, backups, archives, and exports that must be preserved.
- Owners responsible for enforcing holds in each system.
- Verification that lifecycle/TTL jobs do not delete held data.
- Auditing of accesses, copies, transfers, and hold releases.
- Conditions and approvers for lifting holds.

Do not invent legal hold obligations or statutory periods on your own. Legal/compliance owners must define scope and applicable requirements for the organization. Upon receiving a hold, halt deletion within the specified scope and document any systems that cannot yet guarantee compliance. Do not sweep unrelated data under a hold without basis.

## 15. Handling Backups, Replicas, and Copies

Deleting data from a primary store does not mean the data has disappeared. Logs can persist in replicas, snapshots, backups, search indexes, exports, local downloads, or caches.

Retention schedules must address:

- Primary stores and replicas.
- Backup frequency, backup retention, and restore behavior.
- Snapshots/versioning/object locks.
- Search indexes and data lake copies.
- Exports to vendors or analytics systems.
- Local downloads and caches.
- Handling under legal holds.
- When copies are purged or age out of backup cycles.

If data must be deleted per policy, determine whether backups can be purged immediately or expire on cycle. If immediate deletion is impossible, isolate the data, restrict restores/access, and document expected policy expiration. When restoring backups, re-apply deletion markers and legal hold states to avoid resurrecting expired or restricted data.

## 16. Protecting Log and Evidence Integrity During Retention

Retention only has value if data is protected against unauthorized modification or deletion. Log/evidence stores must separate write, read, admin, and delete permissions.

Measures:

- Ship logs from sources to a collector/store independent of the runners and workflows generating them.
- Use protected transport and authenticate emitters.
- Encrypt data in transit and at rest per organizational baselines.
- Enforce permissions by role, repository, environment, and incident scope.
- Use versioning, append-only, or immutable/WORM storage where appropriate.
- Audit accesses, exports, retention changes, and deletions.
- Compute hashes/checksums for evidence exports; sign or protect manifests if required.
- Separate storage admin privileges from pipeline log-generation privileges.
- Periodically verify integrity and recoverability.

Immutable storage helps prevent modification/deletion during the lock period, yet does not itself prove original logs were accurate or complete. Verify emitters, clocks, collectors, and shipping pipelines. WORM/object lock must also be configured with the right mode, duration, and admin rights; misconfiguration can leave data deletable too early or locked longer than permitted.

## 17. Time Synchronization and Metadata for Investigability

Long-retained logs lacking timestamps, timezones, or object IDs remain difficult to use. CI, runners, registries, cloud, and deployment systems need synchronized clocks and correlation metadata.

Standardize:

- Store timestamps in UTC or ISO 8601 with explicit offsets.
- Preserve original timestamps and timezones if sources do not use UTC.
- Record both event time and ingestion time when shipping delays exist.
- Use request IDs, run IDs, job IDs, trace IDs, principal/session IDs, and digests for correlation.
- Record source system, schema version, and collector identity.
- Monitor clock drift on runners and critical hosts.
- Never overwrite source timestamps during normalization.

If a runner's clock drifts, timelines can invert the order of credential access and artifact upload. Record known drift and cross-check against trusted time sources. When historical data lacks metadata, document the limitation rather than inserting estimated values as if they were original data.

## 18. Access Permissions and Data Minimization

Log stores can hold more sensitive data than ordinary applications. Access rights must be based on role and scope rather than granting all logs to every developer.

Suggested permissions:

- Developer: view build/test logs for repositories they are authorized to work on.
- Service owner: view deployment and runtime evidence for their services.
- Security responder: access evidence related to assigned incidents.
- Auditor: read-only access scoped to audit boundaries and timeframes.
- Storage operator: manage the storage platform without reading sensitive content by default.
- Retention administrator: modify lifecycle policies via separate approval and auditing.

Apply masking/redaction to unnecessary secrets, tokens, PII, and source fragments. However, do not redact in ways that strip object IDs or investigative links. When sensitive originals must be retained, place them in a tightly scoped evidence vault and generate separate redacted copies for broader access.

Do not use retention as an excuse to store all environment variables, request bodies, or workspace archives. Collect by purpose, minimize fields, bound contents, and document justifications when sensitive data must be kept.

## 19. Lifecycle Automation and Controlled Deletion

Lifecycle policies enforce retention consistently, yet must avoid accidentally deleting evidence under investigation or artifacts still deployed.

A lifecycle process should:

1. Attach data class and retention start time at data creation.
2. Assign owner and storage location.
3. Check legal holds/incident holds prior to expiration.
4. Transition storage tiers if required by the schedule.
5. Notify owners before deleting critical expiring data.
6. Delete or purge via approved methods.
7. Handle replicas, indexes, backups, and exports per schedule.
8. Record minimal deletion records: object reference, policy version, timestamp, and outcome.
9. Spot-check to confirm expired data is truly inaccessible.

Never allow pipeline jobs to set infinite retention or extend lifespans for their own artifacts. Changing retention policies requires an owner, review, and audit. If deletion fails, log a pending/error status and assign remediation to the owner; do not report success just because the lifecycle job ran.

## 20. Example Declarative Retention Policy

The YAML example below illustrates policy structure. `REVIEW_WITH_OWNER` values are placeholders, not recommended durations or legal obligations.

```yaml
retention_policy:
  version: pipeline-evidence-v1
  timezone: UTC
  classes:
    ci_execution_logs:
      purpose: incident-investigation-and-operations
      owner: ci-platform
      retention: REVIEW_WITH_OWNER
      start_event: workflow_run_completed
      storage_tier: hot_then_archive
      legal_hold_supported: true
      redact_secrets: true
    identity_audit:
      purpose: privileged-access-investigation
      owner: iam-security
      retention: REVIEW_WITH_OWNER
      start_event: event_created
      storage_tier: warm_then_archive
      legal_hold_supported: true
    release_evidence:
      purpose: artifact-provenance-and-release-audit
      owner: supply-chain-security
      retention: REVIEW_WITH_OWNER
      start_event: artifact_published
      storage_tier: archive
      immutable: true
      legal_hold_supported: true
  deletion:
    check_legal_hold: true
    record_result: true
    include_replicas_and_backups: true
```

This is an illustrative schema; translate it into configurations supported by your actual storage platform. `immutable: true` must be enforced via native storage mechanisms, not just metadata tags. `REVIEW_WITH_OWNER` must be replaced with approved durations. Never promote this policy to production before verifying lifecycle, archival, replication, and legal hold behaviors.

## 21. Example Pre-Deletion Check for Expired Data

The pseudocode below illustrates a deletion guard. It is not a specific cloud provider API.

```text
for object in retention_candidates:
    policy = policy_for(object.data_class)
    age = now_utc() - object.retention_start

    if age < policy.retention_period:
        continue

    if legal_hold_service.is_held(object.reference):
        record(object, state="held", reason="legal-hold")
        continue

    if incident_service.is_preservation_required(object.reference):
        record(object, state="held", reason="incident-preservation")
        continue

    verify_owner_and_scope(object, policy)
    delete_from_primary_and_managed_copies(object)
    verify_deletion_result(object)
    record(object, state="deleted", policy_version=policy.version)
```

In real implementations, `legal_hold_service` and `incident_service` must be authenticated, audited sources; deletion jobs must not bypass holds. Define behavior for backups that cannot be purged immediately and record expected purge deadlines. If hold or owner scope checks are unavailable, halt deletion for that object rather than assuming no hold applies.

## 22. Meeting Legal, Contractual, and Audit Requirements

Retention requirements can arise from laws, customer contracts, internal standards, audit mandates, or specific investigations. Scope and durations depend on the organization, jurisdiction, data types, and the organization's role. Do not adopt a retention period found online for all logs without confirmation from legal/compliance owners.

Governance process:

- Inventory log/evidence types and storage locations.
- Identify data owners, data controller/processor roles where relevant, and classifications.
- Gather applicable requirements from legal, privacy, compliance, security, and contracts.
- Record requirement source, data scope, duration, and review date.
- Define legal hold, access, export, and deletion behaviors.
- Verify retrieval capability within required timeframes.
- Retain evidence of retention configuration and test results.
- Review when products, markets, contracts, or obligations change.

When requirements conflict—for instance, one obligation requiring evidence preservation while another requires deleting personal data—escalate to legal/privacy owners to evaluate scope, minimization, pseudonymization, or data separation. Do not resolve conflicts unilaterally by keeping everything or deleting everything.

## 23. Testing Evidence Retrievability and Recovery

Retention only works if teams can locate and read data when needed. Archives may be cheap while restore times are long; indexes can expire before object stores; encryption keys can be rotated or lost.

Periodic tests:

- Query by run ID, commit SHA, artifact digest, principal/session ID, and deployment ID.
- Archive restores succeed within target investigative timeframes.
- Legacy schemas/versions remain parseable or have migration paths.
- Encryption keys and archive access permissions remain valid.
- Indexes/references do not point to deleted objects.
- Evidence hashes/checksums verify cleanly.
- Backup restores preserve legal holds and deletion markers.
- On-call owners and emergency access procedures are defined.

Conduct restore tests using copies or test data without altering original evidence. Record search, restore, and verification timings. If a log source cannot be retrieved within required windows, re-evaluate storage tiers, indexing, or critical evidence export workflows.

## 24. Handling Incidents When Logs Approach Expiration

If an incident is discovered close to log expiration, rapidly identify which sources face automated deletion and apply preservation holds across the proper scope.

Steps:

1. Identify the incident ID, timeframe, and relevant objects/references.
2. List CI logs, runner telemetry, identity audits, registry events, artifact evidence, and deployment records.
3. Check retention deadlines, archive tiers, and backup expirations.
4. Request authorized holds, recording scope and owner.
5. Verify lifecycle jobs exclude held objects.
6. Export critical evidence into an investigative store with access controls, hashes, and chain of custody.
7. Check replicas, indexes, backups, and other exports.
8. Document already-expired or unrecoverable data as evidence gaps.
9. Post-incident, lift holds with approval and return data to appropriate schedules.

Do not extend retention across the entire platform for a single incident if object scope can be isolated. Conversely, do not preserve only CI job logs while letting related cloud audits or registry events expire. The incident owner must confirm the evidence set suffices to reconstruct source-to-deploy.

## 25. Common Retention Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| One TTL for all log types | Critical data expires early or sensitive data is kept too long | Use a retention matrix by data class and purpose |
| Relying solely on CI provider defaults | Audit/runner/approval logs may have differing retention | Verify each source and export when needed |
| No defined retention start time | Systems calculate expiry inconsistently | Define start events per data class |
| Keeping logs without artifact digests/provenance | Cannot link logs to released content | Retain release evidence by digest and run ID |
| Keeping raw logs indefinitely | Higher costs and data exposure risk | Define clear purposes, TTLs, archives, and minimization |
| Deleting primary while forgetting replicas/backups/indexes | Data persists unexpectedly | Manage lifecycles across all copies |
| Lifecycle jobs ignoring legal holds | May delete preserved evidence | Check holds before deletion and audit results |
| Misconfigured immutable storage | Evidence can be deleted early or locked too long | Verify mode, retention period, and admin permissions |
| Unsynchronized clocks | Investigative timelines become disordered | Use UTC/offsets, event time, ingestion time, and clock monitoring |
| No owner for data classes | Nobody is accountable for retention and deletion | Assign owners and review periodically |
| Never testing restores | Evidence exists yet cannot be retrieved | Practice search/restore/integrity verification drills |
| Not keeping scanner/database history | Cannot explain past gate decisions | Store tool, rule, database, and policy versions |
| Logging secrets and keeping them long-term | Expands credential exposure window | Redact, restrict access, rotate, and keep controlled investigative copies |

## 26. Checklist for Building and Operating a Retention Schedule

- [ ] Inventory all log/evidence sources across the source-to-deploy chain.
- [ ] Every data class has a purpose, owner, classification, and retention start event.
- [ ] Durations are set based on risk, investigative needs, and verified organizational requirements.
- [ ] Avoid applying one global TTL across CI, IAM, runner, registry, artifact, and deployment evidence.
- [ ] Maintain a retention matrix covering primary, replicas, indexes, archives, backups, and exports.
- [ ] Retain SBOMs, provenance, signatures, scan/test evidence, and approvals tied to artifact digests across the release lifecycle.
- [ ] Logs include run ID, commit SHA, workflow revision, runner ID, principal/session, and proper timestamps.
- [ ] Timestamps are normalized with timezone/offset preserved, distinguishing event time from ingestion time.
- [ ] Secrets, tokens, private keys, and PII are minimized/redacted per policy.
- [ ] Evidence stores have encryption, access controls, auditing, and integrity protection.
- [ ] Legal holds/incident preservation have procedures, owners, and pre-deletion checks.
- [ ] Lifecycles handle replicas, backups, indexes, and exports, not just primary stores.
- [ ] Deletions are logged and verified.
- [ ] Retention policy changes require review/approval and versioning.
- [ ] Archive restores, searches, checksums, and key recovery are tested periodically.
- [ ] Procedures exist for incidents discovered near log expiration.
- [ ] Retention/telemetry gaps are documented with remediation plans.

Proper retention enables organizations to keep enough evidence to reconstruct pipeline operations while controlling costs and data exposure risks. Classify CI logs, identity audits, runner telemetry, registry events, artifact evidence, and deployment records by purpose; assign owners, start milestones, and approved durations; synchronize links across commits, runs, digests, and environments; and protect data with access controls, integrity checks, legal holds, and verifiable deletion. When investigations arise, teams must be able to locate and verify evidence within required timeframes; when retention purposes expire, data must follow approved lifecycles rather than arbitrary retention or deletion.
