# Verifying Entry Criteria for Artifacts, Configuration, Data, and Permissions

Before bringing a service into production, the deployment team must prove that the exact right artifact will be released, configuration fits the target environment, data is ready, and identities hold the required permissions. These are the entry criteria for go-live. If any component is wrong, missing, or unverified, deployment can introduce hard-to-detect failures: releasing the wrong image, pointing to a staging endpoint, running an incompatible data migration, workloads failing to read secrets, or deployment accounts holding overly broad permissions.

Go-live readiness is more than checking a green pipeline. A pipeline can build successfully while the artifact lacks verified provenance; configuration can parse cleanly while pointing to the wrong database; data can exist without being migrated or reconciled; operators can log in while lacking required permissions or holding unapproved admin rights. Every condition must be tied to an acceptance criterion, an evidence source, an accountable owner, and an action when unmet.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, the go-live plan connects ownership, SLI/SLO, capacity, alerting, runbooks, incident response, security, and continuity into a controlled deployment decision. Checking artifacts, configuration, data, and permissions is a critical preflight step to ensure the service can start, serve the right business flows, and operate safely. The Operational Readiness Review (ORR) must confirm these criteria with evidence matching the exact version, environment, and go-live scope.

## 1. Objectives of Go-Live Preflight

Preflight is the set of checks performed before starting a deployment or shifting traffic. It confirms that release inputs match the plan, are traceable, and are approved.

### 1.1. Four Groups of Entry Criteria

| Group | Key Question | Example Evidence |
|---|---|---|
| Artifact | Is this the exact build reviewed, tested, and approved? | Artifact digest, build record, signature, provenance, test report |
| Configuration | Does config match target environment, endpoints, flags, and limits? | Config diff, schema validation, policy check, deployment manifest |
| Data | Are data, schema, migration, backups, and consistency ready? | Migration plan, backup evidence, reconciliation, data quality report |
| Access | Do humans and workloads have the right identities, permissions, and network paths? | IAM/RBAC review, access test, approval, audit record |

### 1.2. Entry Criteria vs. Deployment Outcomes

Preflight verifies inputs and safe start readiness. After deployment, you still must verify rollout, health, synthetic journeys, SLIs/SLOs, and business outcomes.

For example:

- A matching artifact digest does not prove the application runs healthily.
- Schema-valid configuration does not prove an endpoint is reachable.
- Completed migration does not prove business data is correct.
- Properly granted permissions do not prove on-call staff can access tools during an incident.

Therefore, the go-live plan must include both pre-deployment entry criteria and post-deployment verification criteria.

### 1.3. Defining Release Scope

Before running checks, record:

- Services, components, and business journeys being released.
- Release ID, change ID, and deployment time.
- Environment, account, cluster, region, and tenant.
- Target artifact and config versions.
- Relevant data stores, schemas, and migrations.
- Executor, approver, Service Owner, and on-call.
- Traffic scope, canary percentage, and blast radius.
- Rollback/recovery plan and stop conditions.

If exact resources or scope cannot be identified, preflight cannot be considered complete.

## 2. Managing Artifact Identity and Integrity

An artifact is a deployable output such as a container image, binary, package, chart, static bundle, or database migration package. It is vital to know where the artifact originated, which pipeline built it, whether it was altered, and whether it is the exact artifact tested.

### 2.1. Identifying the Exact Artifact

The release manifest should record:

- Service/component name.
- Artifact type and repository/registry.
- Version or immutable digest.
- Build ID and source commit.
- Released branch/tag.
- Build pipeline and toolchain version.
- Creation timestamp and creator human or workload identity.
- Compatible platform/architecture.
- Related dependencies and base image.

Prefer referencing artifacts by immutable digest rather than mutable tags that can be overwritten. A tag like `latest` or `stable` does not prove the exact bytes being deployed.

### 2.2. Tracing Source to Artifact

The provenance chain should link:

~~~text
Source commit
    -> Reviewed change / pull request
    -> Build pipeline and builder identity
    -> Build inputs and dependency versions
    -> Artifact digest
    -> Test and scan results
    -> Signature / provenance attestation
    -> Release approval
    -> Deployment record
~~~

If an artifact is copied across registries or repositories, verify the digest before and after copying. Never rebuild a different artifact under the excuse of "same source commit" if the release plan requires the exact tested artifact; toolchains, dependencies, or build environments can alter output.

### 2.3. Verifying Signatures and Provenance

For artifacts supporting signing or attestation, verify:

- Valid signature and trust chain.
- Signer identity is authorized to release.
- Digest in the signature matches the deployed artifact.
- Provenance references the right source commit and build.
- Builder/workflow is on the allowlist.
- Attestation has not been revoked or violated policy.
- Artifact does not originate from an unapproved repository.

A valid signature proves the artifact was signed by that identity and has not been altered since signing under that mechanism. It does not by itself prove source safety or sufficient testing; combine it with review, scan, and test evidence.

### 2.4. Checking Dependencies and Third-Party Software

Verify:

- Managed lockfiles or dependency manifests.
- Library and base image versions.
- SBOM or component inventory when policy requires.
- Vulnerability scans and license reviews.
- Runtime compatibility and deprecations.
- Package provenance and download sources.
- Exceptions for unpatched vulnerabilities.

A vulnerability exception needs an owner, rationale, scope, compensating controls, and expiry. Never reuse an old scan result for a new artifact digest when scan policy requires re-scanning.

### 2.5. Verifying Artifact Deployability

Beyond provenance, confirm:

- Artifact is available in a registry reachable from production.
- Image/package supports the target environment's architecture and runtime.
- Image pull identity has read access to the repository.
- Artifact size and startup behavior are acceptable.
- Entry points, health probes, and ports are properly declared.
- Artifact passed tests commensurate with release risk.
- Migration bundle and application version are compatible.

Never use personal credentials to prove production workloads can pull images. Test using the actual identity used by the workload or deployment system.

## 3. Verifying Configuration Before Deployment

Configuration dictates where the application connects, which behaviors are enabled, and how resources are consumed. Syntactically valid configuration can still be semantically wrong or target the wrong environment.

### 3.1. Building a Configuration Inventory

Categorize:

- Environment-specific values: endpoints, regions, namespaces, accounts.
- Service discovery: DNS names, ports, routing, and upstreams.
- Database/cache/queue: connections, pools, timeouts, and topics.
- Security: authentication mode, authorization policies, TLS, and secret references.
- Feature flags: enabled state, targeting, and rollout percentages.
- Resource limits: CPU, memory, connections, concurrency, and quotas.
- Retries/timeouts/circuit breakers.
- Logging, metrics, tracing, and sampling.
- Retention, data residency, and privacy settings.

Every configuration item needs an owner, source of management, version, and change process.

### 3.2. Verifying Environment Binding

Confirm values point to the right targets:

| Component | Item to Verify |
|---|---|
| Cloud account/project | Correct organization and production account |
| Region/zone | Approved location |
| Cluster/namespace | Target cluster and namespace |
| Database | Correct hostname, database/schema, and role |
| Queue/topic | Correct broker, topic, and consumer group |
| Cache | Correct endpoint, TLS, and namespace/key prefix |
| External API | Correct base URL, tenant, and API version |
| DNS | Correct public/private zone and resolver path |
| Observability | Correct project, environment label, and alert route |

Never leave staging or sandbox endpoints in production config unless intentional, approved, and explainable.

### 3.3. Schema and Semantic Validation

Validate configuration at two layers:

- **Schema validation:** data types, required fields, enums, ranges, and formats.
- **Semantic validation:** whether values make sense in context, dependencies exist, feature flags are compatible, and values do not conflict.

For instance, a 30-second timeout may pass schema checks yet exceed an upstream request deadline; a replica count of 20 may be valid yet exceed quota; TLS enabled may be valid yet the trust bundle lacks the required CA.

### 3.4. Diff Between Tested Config and Production Config

Review diffs by category:

- Endpoint and dependency changes.
- Secret reference or identity changes.
- Timeout/retry/concurrency changes.
- Resource request/limit changes.
- Feature flag and targeting changes.
- Logging/telemetry and alert route changes.
- Data retention or security policy changes.

Every diff requires a rationale, owner, and risk-appropriate approval. Never copy entire configs from staging to production when environment values differ; nor manually edit production outside config management without recording drift.

### 3.5. Secret and Credential References

Verify:

- Secret references exist and point to the right secret version.
- Workload identity has permission to read the exact secret.
- Secrets are valid and unrevoked.
- Rotation schedules and expiries are managed.
- Certificate chains and hostnames match.
- Secrets are not hardcoded in manifests, images, logs, or pipeline outputs.
- Operators do not need to view plaintext secrets when only configuring references.

Never print secrets to consoles or tickets to prove they exist. Use health checks or controlled auth tests and store sanitized results.

### 3.6. Feature Flags and Rollout Configuration

Before go-live, verify:

- Are default flag states safe?
- Is targeting by tenant/region/user accurate?
- Are canary percentages and ramp-up schedules approved?
- Is there a kill-switch flag to turn off failing capabilities?
- Are flags compatible with both old and new versions?
- Who is authorized to toggle them and where is it audited?
- Is there a deadline to clean up temporary flags?

A flag created without an owner or a way to disable it becomes a long-term operational risk.

## 4. Verifying Data Readiness

Data includes database records, schemas, objects, queues, caches, indexes, reference data, or vendor-supplied data. Go-live must ensure the application and data are compatible, recoverable, and meet business requirements.

### 4.1. Data Readiness Checklist

Verify:

- Data owner and classification.
- Current schema/version and post-migration schema/version.
- Data migration scripts and execution order.
- Data volume, growth, and capacity.
- Completeness, validity, uniqueness, and referential integrity.
- Encoding, timezone, locale, and precision.
- Retention, archival, and deletion policies.
- Backups, restore points, and encryption keys.
- Replication lag, consistency, and recovery point.
- Queue backlog, poison messages, and dead-letter queues.
- Cache/index warm-up or rebuild requirements.
- Data reconciliation and business acceptance.

### 4.2. Migration Compatibility

Evaluate migrations for:

- Can it run once or must it support retries?
- Is it idempotent?
- Does it cause locking or table rewrites inducing downtime?
- Is it compatible with the old application version during rollout?
- Can expand-and-contract be used?
- Is batched backfilling required?
- Are checkpoints, progress metrics, and stop conditions present?
- Can it roll back, or must it roll forward?

For zero/low-downtime deployments, compatibility must generally be maintained while old and new versions coexist. Breaking migrations require clear sequencing and cutover.

### 4.3. Expand-and-Contract Pattern

Example of renaming a data field:

1. **Expand:** add the new field while keeping the old field.
2. Deploy application code capable of reading both and writing per compatibility rules.
3. Backfill data into the new field in batches.
4. Reconcile counts and content.
5. Switch read paths to the new field.
6. Monitor for a sufficient duration.
7. **Contract:** drop the old field only after all consumers have migrated and the rollback window has closed.

Never drop columns or change semantics in the initial release if older application instances still rely on them.

### 4.4. Data Migration Preflight

Before running production migrations:

- Verify exact database, schema, and environment.
- Verify backups and restore capability.
- Check migration identity permissions.
- Assess locks, duration, I/O, and storage headroom.
- Test-run the migration on a representative dataset.
- Confirm script version and checksum.
- Define batch size, rate limits, and checkpoints.
- Assign monitoring owners and stop/rollback decisions.
- Record expected row counts or reconciliation rules.

### 4.5. Backups and Recovery

Backup evidence must match the data state immediately prior to go-live. Check:

- Did the latest backup complete and is it accessible?
- Are encryption keys and restore permissions working?
- Does the backup cover databases, objects, and related metadata?
- Are restore tests representative in volume and dependencies?
- Do RTO/RPO meet requirements?
- Are there in-flight transactions or messages requiring reconciliation?

A successful backup job does not prove a successful restore. For hard-to-reverse data changes, verify the restore path before starting.

### 4.6. Queue and Event Readiness

For asynchronous systems, verify:

- Topics/queues and subscriptions exist.
- Schema registry and event versions are compatible.
- Producer/consumer identities have publish/consume permissions.
- Retention, partitions, replication, and quotas.
- Consumer groups, offsets, and checkpoints.
- DLQs and replay procedures.
- Idempotency and duplicate handling.
- Current backlog and drain times.

Never replay production messages bypassing idempotency or without rate limits. Old events can trigger unwanted side effects once the new version is live.

## 5. Verifying Identities and Access Permissions

Go-live must verify permissions for operators, deployment automation, workloads, and post-handover operations. Successful login does not mean permissions are correct or narrow enough.

### 5.1. Distinguishing Identity Groups

| Identity | Purpose | Key Checks |
|---|---|---|
| Human operator | Deploy, monitor, handle incidents | SSO/MFA, roles, approvals, audit |
| Deployment identity | CI/CD or release controller | Tokens, scope, environment restrictions, expiry |
| Workload identity | Application accessing DB/API/secrets | Audience, roles, secret access, rotation |
| Migration identity | Executing schema/data migrations | Minimal DDL/DML rights, expiry, audit |
| Break-glass identity | Emergency access when primary paths fail | Custody, approvals, scope, alerts, revocation |
| Vendor/service account | Integrations with external systems | Ownership, secret lifecycle, API scopes, quotas |

Never use a single shared admin account for all purposes. Separating identities enables precise revocation and auditing.

### 5.2. Least Privilege and Scope

Assess:

- Which resources and environments can the identity access?
- Which actions are needed: read, deploy, patch, migrate, delete?
- Does access spill into other production accounts or tenants?
- Are permissions time-bound or persistent?
- Can short-lived credentials or workload identities be used?
- Is independent approval required for high-risk actions?
- Do audit logs record actor and resource?

Granted permissions must be strictly sufficient for the task. Broad permissions "just in case" expand blast radius and hinder containment if credentials leak.

### 5.3. Testing Effective Permissions

Do not merely read policies. Run positive and negative tests:

- Positive: the identity can perform required actions on authorized resources.
- Negative: the identity is denied when accessing out-of-scope resources or actions.

Kubernetes example:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments --namespace=production
kubectl auth can-i patch deployments --namespace=production
kubectl auth can-i delete secrets --namespace=production
~~~

These commands illustrate permission checks in the current context; they do not grant rights or replace approvals. Results must match expected roles. If a deployment identity does not need to delete secrets, the negative check must confirm denial.

### 5.4. Verifying Secret and Data Read Access

Verify:

- Workloads read exact secret references.
- Operators cannot view plaintext secrets unnecessarily.
- Migration identities hold rights only on target schemas/tables.
- Support/vendor accounts access only authorized data.
- Audits log privileged access.
- Temporary permissions expire or are revoked post-go-live.

### 5.5. Break-Glass and Emergency Access

Ensure:

- Assigned owner and custodian.
- Activation flow does not depend entirely on systems prone to outage.
- Policy-compliant approval or dual control.
- Defined scope and duration.
- Alerts upon usage.
- Revocation/rotation and post-use review.

Never use break-glass identities for routine deployments.

## 6. Verifying Workload and Dependency Access

An application can start up yet fail when calling dependencies due to missing IAM permissions, DNS, certificates, or secrets. Test from the actual execution identity and network path.

### 6.1. Dependencies to Verify

- Databases and connection pools.
- Queues, topics, and schema registries.
- Caches and object storage.
- Identity/token endpoints.
- Secrets managers, KMS, and PKI.
- DNS, service discovery, and network egress.
- External vendor APIs.
- Telemetry ingestion, logging, and paging.

### 6.2. Per-Flow Verification

For each dependency, record:

- Hostname/resource identifier.
- Environment and region.
- Identity used.
- Required permissions/actions.
- Network route and TLS requirements.
- Timeouts, retries, and quotas.
- Non-side-effecting test method.
- Expected response and owner.

A `curl` from a laptop does not prove a production pod can connect. Prefer testing from an environment and identity matching the workload, using safe operations and test data.

### 6.3. Verifying Networking and Certificates

Verify:

- DNS resolution from the workload network.
- Firewalls/security groups/network policies.
- TLS hostnames, chains, expiries, and trust stores.
- mTLS client certificates if applicable.
- Proxy/egress gateways and allowlists.
- Time synchronization affecting certificates/tokens.

Never disable TLS validation to make connections succeed. If a certificate is invalid, fix the trust chain or certificate properly.

## 7. Preparing the Release Manifest and Preflight Record

A release manifest is a structured record of what will be deployed and required conditions. It lets reviewers compare plan against reality before and after go-live.

### 7.1. Proposed Fields

| Group | Fields |
|---|---|
| Release | Release ID, change ID, service, owner, planned window |
| Artifact | Repository, digest, source commit, build ID, signature |
| Configuration | Config version, environment, flag state, secret references |
| Data | Schema version, migration ID, backup reference, reconciliation |
| Access | Human approver, deploy identity, workload identity, migration role |
| Scope | Account, region, cluster, namespace, tenant, traffic percentage |
| Dependencies | Database, queue, DNS, vendor API, KMS, observability |
| Safety | Preconditions, stop conditions, rollback/recovery |
| Verification | Smoke test, synthetics, SLI/SLO, business acceptance |
| Evidence | Test reports, approval records, audit references |

### 7.2. Sample Release Manifest

~~~yaml
release:
  id: checkout-2026-12-01-01
  service: checkout
  environment: production
  change_id: CHG-EXAMPLE
  planned_window: "2026-12-01T20:00:00Z"
artifact:
  repository: registry.example.test/checkout
  digest: "sha256:REPLACE_WITH_VERIFIED_DIGEST"
  source_commit: "REPLACE_WITH_COMMIT"
  build_id: "REPLACE_WITH_BUILD_ID"
  signature_verified: true
configuration:
  version: "checkout-prod-config-v18"
  feature_flags:
    new_checkout_flow: false
data:
  schema_version: "v42"
  migration_id: "MIG-042"
  backup_reference: "REPLACE_WITH_BACKUP_ID"
access:
  deploy_identity: "checkout-release-workload"
  migration_identity: "checkout-migration"
  approver_role: "production-change-approver"
scope:
  region: "region-a"
  cluster: "prod-cluster-a"
  namespace: "checkout"
  initial_traffic_percent: 5
~~~

Values in this sample are placeholders. Real manifests must pull from authoritative release/configuration systems and be verified prior to use; never use sample strings as real digests or change IDs.

## 8. Building the Preflight Checklist and Gates

Checklists translate entry criteria into verifiable steps. Every line needs an expected result, evidence, and owner.

### 8.1. Preflight Matrix

| Gate | PASS Condition | Evidence | Owner |
|---|---|---|---|
| Artifact identity | Digest matches release manifest and test report | Registry digest, build/provenance record | Release Engineer |
| Artifact trust | Signatures and provenance valid | Verification output, attestation | Security/Platform |
| Artifact quality | Tests and scans meet policy or approved exception | CI report, vulnerability report | Engineering Owner |
| Config | Schema and semantic validation pass | Config validation, reviewed diff | Service Owner |
| Environment binding | Endpoints/accounts/regions target production | Environment fingerprint | Platform Owner |
| Secrets | References, permissions, and expiries valid | Secret access test, audit | Security/IAM |
| Data migration | Scripts/versions/sequences tested with stop/recovery | Migration rehearsal | Data Owner |
| Backups | Backups and restore path verified | Backup/restore evidence | Database Owner |
| Data quality | Completeness/consistency criteria met | Reconciliation report | Business/Data Owner |
| Human access | Deployers and on-call hold scoped permissions | Access test, approval | IAM/Operations |
| Workload access | Workload identity reaches required dependencies | Integration test, audit | Service Owner |
| Change approval | Change and go-live window approved | Change record | Change Authority |
| Rollback | Rollback/recovery viable with triggers | Tested runbook | Release/Operations |

### 8.2. PASS, FAIL, BLOCKED, and NOT APPLICABLE

- **PASS:** criterion met with full-scope evidence.
- **FAIL:** check executed and failed.
- **BLOCKED:** unable to verify due to missing dependencies, access, environment, or evidence.
- **NOT APPLICABLE:** inapplicable, with rationale and reviewer confirmation.

Never treat BLOCKED as PASS. NOT APPLICABLE requires explaining why the control does not apply to the specific service or release.

### 8.3. Go/No-Go Rules

Before go-live, define:

- Which gates are mandatory.
- Which gates allow exceptions.
- Who holds authority to accept residual risk.
- Which risks are non-waivable blockers.
- Guardrails if deploying conditionally.
- Exception expiration and review triggers.

A high overall checklist score cannot compensate for an unmet mandatory gate in data, security, or permissions.

## 9. Sequential Preflight Procedure

Order may vary by architecture, but checks capable of blocking later steps should run prior to production actions.

### Step 1 — Confirm Release and Change

Check release ID, change ID, service, owner, timing, scope, approvals, and communication plan.

### Step 2 — Verify Artifacts

Compare digests, source commits, build IDs, signatures, provenance, and test reports against the release manifest.

### Step 3 — Verify Configuration

Check config versions, environment binding, schema, semantic rules, feature flags, and secret references.

### Step 4 — Verify Data

Check schema compatibility, migrations, backups, data quality, queues, and reconciliation plans.

### Step 5 — Verify Permissions

Check human, deploy, workload, and migration identities; run positive/negative authorization tests.

### Step 6 — Verify Dependencies

Check DNS, networking, TLS, databases, queues, vendors, KMS, observability, and quotas.

### Step 7 — Verify Recovery

Confirm rollback, restore, stop conditions, owners, and emergency contacts.

### Step 8 — Aggregate Evidence

Link each gate result to test runs, approvals, config versions, and verifiers.

### Step 9 — Go/No-Go Review

Service Owner, Operations, and approvers review gates, blockers, exceptions, and residual risks.

### Step 10 — Lock Release Inputs

Once preflight passes, freeze or version artifacts/config/data plans. If changes occur after sign-off, run impact analysis and re-preflight affected parts.

## 10. Managing Changes After Preflight

A preflight pass becomes invalid if artifacts, configs, data, or permissions change before deployment.

### 10.1. Triggers Requiring Re-Verification

- Artifact digest or source commit changes.
- Build is recreated or re-signed.
- Config/secret reference/feature flag changes.
- Migration script or schema version changes.
- New backup fails to complete or restore path changes.
- Roles, tokens, credentials, or approvals change.
- Deployment target, region, cluster, or namespace changes.
- Vendor quotas, endpoints, or certificates change.
- Change window moves and environmental conditions shift.

### 10.2. Never Apply Approval to Different Inputs

Approvals must bind to a specific release manifest or version. If digests change, config diffs shift, or migration scripts are edited, re-evaluate affected parts and obtain fresh approvals per policy.

### 10.3. Freeze Windows and Change Control

Between preflight and go-live:

- Restrict changes outside release scope.
- Log emergency changes.
- Monitor drift in critical dependencies.
- Re-confirm artifacts/configs remain intact at deployment time.
- Hold authority to abort if environmental conditions change.

Never use a freeze as an excuse to skip urgent security patches. Emergency changes follow dedicated processes and impact assessments.

## 11. Runbook for Handling Preflight Failures

When a gate fails or blocks, the coordinator must know where to stop, who resolves it, and what conditions permit resuming.

### 11.1. Artifact Mismatch

1. Halt the release.
2. Compare digests across manifest, registry, and test reports.
3. Identify which artifact was tested and approved.
4. Never manually re-tag or rebuild outside the pipeline.
5. Create a new release record or update the manifest per process.
6. Re-run appropriate scans/tests/signature verification.

### 11.2. Invalid Configuration

1. Halt deployment.
2. Identify configuration source and version.
3. Check environment binding, semantic validation, and secret references.
4. Fix within the configuration management source.
5. Review diffs and re-run validation.
6. Confirm zero manual drift outside management systems.

### 11.3. Data/Migration Unready

1. Do not start migrations or traffic shifts.
2. Verify backups, schema, and data state.
3. Assess locks, duration, capacity, and consistency.
4. Engage Data Owner/DBA and Service Owner.
5. Choose to fix migration, add capacity, backfill, or adjust rollout sequence.
6. Proceed only after rehearsal and proper approvals.

### 11.4. Missing or Overly Broad Permissions

1. Halt operations relying on those permissions.
2. Verify identity and resource scope.
3. Submit access requests per defined roles.
4. Run positive and negative tests.
5. Confirm audit logging and expiry for temporary permissions.
6. Revoke excess privileges or stale credentials.

Never share accounts or grant global admin to bypass a gate.

## 12. End-to-End Example: Preflight for a Checkout Release

The following example illustrates checking a release before shifting production traffic. Names and figures are illustrative.

### 12.1. Context

- Service: `checkout`.
- Release: new version supporting a new payment flow.
- Scope: single region, 5% canary traffic.
- Dependencies: database, queue, payment API, identity, secrets manager.
- Migration: add transaction status table and index.
- Rollback: revert to previous application version; migration must stay backward-compatible.

### 12.2. Artifact Gate

- Release manifest points to an immutable image digest.
- Digest matches the artifact that passed integration and security tests.
- Provenance points to exact source commit and builder identity.
- Signature verification passes.
- Any vulnerability exceptions carry owners and expiries.

If the pipeline rebuilds the image after testing, verify the new digest; never reuse scan results from an old digest.

### 12.3. Configuration Gate

- Database endpoint points to the production region.
- Payment API uses the approved production tenant.
- Timeouts and retries fit within business deadlines.
- Feature flag defaults to off with accurate canary targeting.
- Secret references point to valid versions.
- Workload identity holds rights to read secrets and call dependencies.
- Telemetry labels and alert routes match service/environment.

### 12.4. Data Gate

- Latest backup completed and restore evidence remains valid.
- Migration rehearsal passed on a representative dataset.
- New schema is compatible with the old application version during rollout.
- Index build stays within maintenance/latency budgets.
- Reconciliation rules identify transactions in ambiguous states.
- Queue consumers support both old and new event versions during transition.

### 12.5. Access Gate

- Release identity deploys only to the `checkout` cluster/namespace.
- Migration identity holds only required rights on the target schema.
- Workload identity accesses payment credentials and database.
- On-call holds read access to dashboards, logs, and runbooks.
- Negative tests confirm release identity cannot access other namespaces or read unrelated secrets.

### 12.6. Go/No-Go

Begin canary only when all mandatory gates PASS, change is approved, rollback and stop criteria are ready, and accountable owners are present. If migration or permission tests are BLOCKED, hold the release at NO-GO until evidence or properly authorized exceptions exist.

### 12.7. After Canary Begins

- Monitor availability, latency, and payment success rate.
- Check queue age and duplicate transactions.
- Verify synthetic checkout.
- Ramp traffic in approved increments.
- Halt ramp-up if guardrails breach.
- Record evidence and verifiers at each stage.

Preflight does not replace post-deploy verification. Post-canary observations can force a rollout halt even when all preflight inputs were valid.

## 13. Protecting Data and Information in Release Evidence

Release manifests and preflight reports may contain internal endpoints, account IDs, role names, data volumes, or security details. Safeguard them:

- Never store plaintext passwords, tokens, private keys, or secrets.
- Mask personal data and transaction payloads.
- Use secret references and immutable artifact digests.
- Enforce access controls on viewing/editing release evidence.
- Audit approvals and manifest modifications.
- Retain evidence per retention policies.
- Maintain versions and change ID links.
- Never leak sensitive data into pipeline logs or screenshots.

Evidence must be sufficient for review without introducing exposure risks.

## 14. Evidence in the Operational Readiness Review

ORR must verify that go-live inputs are checked across the right scope and traceable to the release. Reviewers should examine content, owners, results, and post-sign-off change conditions.

| Item | Evidence to Review | Readiness Question |
|---|---|---|
| Release scope | Release/change ID, service, environment, region, traffic scope | Do we know precisely what is being released? |
| Artifact identity | Digest, source commit, build ID, repository | Is the deployed artifact the exact tested artifact? |
| Artifact trust | Signature, provenance, SBOM/scans, exceptions | Are provenance and components verified? |
| Configuration | Version, diff, schema/semantic validation | Does config match the environment and dependencies? |
| Secrets | Secret references, identity permissions, expiry | Can workloads fetch secrets safely? |
| Data readiness | Schema, migration rehearsal, data quality, reconciliation | Is data compatible and fit for cutover? |
| Backup/recovery | Backup records, restore tests, RTO/RPO | Can we recover if migration or release fails? |
| Human access | SSO/MFA, roles, approvals, on-call access | Do deployers and operators hold proper rights? |
| Workload access | IAM/RBAC, service identity, dependency tests | Does the app hold least privilege and reach dependencies? |
| Change control | Approvals, windows, freeze/exceptions | Are owners and decision authorities clear? |
| Rollback/stop | Runbooks, triggers, tested procedures | Can we halt or roll back if guardrails breach? |
| Evidence traceability | Test IDs, timestamps, fingerprints, owners | Do results bind to exact artifact/config/data versions? |

### Go-Live Input Readiness Checklist

- [ ] Release ID, change ID, service, and deployment scope defined.
- [ ] Immutable artifact digest matches manifest and test reports.
- [ ] Source commit, build ID, and builder identity are traceable.
- [ ] Signature/provenance verified per policy.
- [ ] Dependency scans and exceptions have owners/expiries.
- [ ] Config schema and semantic validation pass.
- [ ] Endpoints, accounts, regions, clusters, and namespaces match production.
- [ ] Feature flags, rollout percentages, and kill switches confirmed.
- [ ] Secret references, certificates, and workload access valid.
- [ ] Schemas/migrations rehearsed and compatible with rollout sequence.
- [ ] Backup/restore evidence meets recovery requirements.
- [ ] Data quality, reconciliation, and queue readiness meet criteria.
- [ ] Human, deployment, workload, and migration identities scoped properly.
- [ ] Negative authorization tests confirm out-of-scope access is denied.
- [ ] DNS, networking, TLS, and dependency connectivity tested from target environment.
- [ ] Change approvals, go-live window, and accountable owners confirmed.
- [ ] Rollback, stop conditions, and incident contacts ready.
- [ ] Evidence stored, versioned, and linked to the release.
- [ ] Post-sign-off changes trigger re-assessment and re-preflight.

If a mandatory condition is unmet or lacks reliable evidence, hold at NO-GO or limit scope per organizational risk acceptance procedures. Never use a mostly green checklist to overlook a wrong artifact, incompatible data, or unsafe permissions.

## 15. Common Mistakes

- **Using tags instead of digests:** Tags can be overwritten. Verify immutable artifacts.
- **Rebuilding after testing:** Outputs can differ from the tested artifact. Keep the same digest end-to-end.
- **Checking only config syntax:** Types may be valid while endpoints or quotas are wrong. Run semantic validation.
- **Copying staging config to production:** Can carry wrong endpoints, credentials, or flags. Review environment binding and diffs.
- **Storing secrets in manifests:** Easily leaked via source control or logs. Use secret references and workload identities.
- **Testing only login:** Fails to verify authorization. Run positive/negative permission tests.
- **Deploying with admin rights:** Expands blast radius and hinders audits. Grant narrow task-scoped roles.
- **Running migrations without backup/restore evidence:** Hard to recover from bad data. Verify recovery before hard-to-reverse actions.
- **Ignoring backward compatibility:** Old application versions can break during rollout. Use expand-and-contract and sequencing.
- **Treating backup job success as restore proof:** Does not prove RTO/RPO. Run representative restore tests.
- **Skipping queue and event version checks:** Old/new consumers may misprocess or duplicate. Check schemas, offsets, and idempotency.
- **Skipping workload identity tests:** Laptop connectivity does not mean production pods can reach dependencies. Test from the actual runtime identity.
- **Failing to lock release inputs after approval:** Artifacts/configs can change unapproved. Bind approvals to exact manifests/versions.
- **Treating BLOCKED as PASS:** Missing results do not equal success. Keep gates open and clear blockers.
- **Lacking stop conditions:** Preflight passes but the team does not know when to stop if conditions change. Attach guardrails, owners, and triggers.

Verifying entry criteria for artifacts, configuration, data, and permissions ensures releases deploy from the right source with expected behavior, compatible data, and properly scoped identities. When every gate has acceptance criteria, evidence, an owner, and failure handling, teams can make clear go/no-go decisions and maintain post-deployment traceability. This forms the foundation for ORR to confirm the service can enter production and hand over to operations safely.
