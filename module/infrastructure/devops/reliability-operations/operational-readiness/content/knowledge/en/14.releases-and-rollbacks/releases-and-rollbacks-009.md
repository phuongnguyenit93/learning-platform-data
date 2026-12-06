# Verifying Artifacts, Configuration, and Data After Rollback

A rollback is complete only when the service has returned to a safely operable state. A pipeline succeeding at redeploying the old version or a traffic-shifting command completing does not prove this. The team must verify that the exact artifact is running, effective configuration matches that version, data remains consistent, and critical business journeys function normally.

Rollback can revert binaries or traffic to a prior version, yet it does not automatically undo migrations, committed transactions, emitted messages, written caches, or external side effects. If the new version altered data into a format the old version cannot parse, bringing back the old application can worsen the situation. Therefore, post-rollback verification must encompass both application state and data state, backed by runtime and business evidence.

In Operational Readiness, this workflow tells on-call responders which objectives the rollback achieved, which limitations remain, and when traffic may reopen or the incident may close. This lesson belongs to the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, linking releases and rollbacks with artifact integrity, configuration management, data consistency, SLIs/SLOs, runbooks, and operational handover.

## What Does Rollback Actually Mean?

Rollback returns one or more parts of a system to a prior release state or a confirmed safe state. Depending on architecture, rollback may only shift traffic, swap artifacts, restore configuration, reverse a data change, or restore from backup. These actions carry different scopes and risks.

| Action Type | What Changes? | What Must Be Verified |
|---|---|---|
| Traffic rollback | Routes requests from the new version back to the stable version | Routers, load balancers, ingress, DNS, or service selectors actually point to the intended backend |
| Application rollback | Redeploys the prior version's artifact | Every replica, worker, scheduler, and job runs the exact approved artifact |
| Configuration rollback | Restores pre-change configuration or feature flags | Effective values, secret references, policies, and external config sources reverted to a compatible state |
| Data rollback | Returns data to a prior point or transforms it backward | Data loss, committed transactions, cross-system consistency, and business approval |
| Infrastructure rollback | Restores manifests, topology, networking, or platform resources | Infrastructure, permissions, routes, storage, and dependencies meet the desired state |
| Forward recovery | Retains current data and deploys a fix to move to a valid state | Compatible fix, reconciled data, and recovered business journeys |

A rollback may combine several action types, but should not collapse them into a single "success" status. For instance, traffic may revert to the old version while the database remains on the new schema. That can be right if the new schema is backward-compatible; or it can be a failure state if the old version cannot read newly written data.

### Defining the Target State Before Checking

Before verifying, know which target state the rollback aimed to achieve:

- Which release/version counts as the last known-stable version?
- Which artifact digest—not just tag or version number—must be running?
- Which configuration, feature flags, and secret references correspond to that release?
- Which schema and data version is permitted to remain?
- Which workers, consumers, schedulers, and clients must remain compatible?
- Should traffic reopen completely or only partially?
- Which SLIs/SLOs, business invariants, and observation window must pass before closing the incident?

Never use "revert to previous version" as a target state description. Record the exact release ID, artifact digest, config revision, schema/migration state, and traffic scope. Without a defined target state, the team cannot prove rollback succeeded.

## Verifying Artifacts After Rollback

An artifact is the actual deployable unit, such as a container image, package, binary, chart, or bundle. Identical version strings do not guarantee identical content if the registry permits overwriting tags or pipelines rebuild artifacts.

### Verifying Artifact Identity

Collect identity details from the approved release and compare them against every running instance. Prefer immutable digests (e.g., SHA-256 of the image manifest) and traceable build metadata. Record:

- Release ID, commit, or source revision.
- Artifact name and immutable digest.
- Build/run ID and artifact creation timestamp.
- Runtime, base image, and critical dependency versions.
- Artifact signature and signature verification outcome if adopted by the organization.
- Corresponding provenance/attestation and SBOM if provided by the pipeline.
- Registry/repository source and target environment.

Never verify solely by tags like `stable`, `latest`, or `previous`. Tags can be moved to different content. If workflows use tags, reconcile the digest actually pulled by the runtime against the digest stored in the release record.

### Verifying All Workloads, Not Just the Main Deployment

A service can comprise APIs, workers, schedulers, migration jobs, sidecars, and consumers. After rollback, the API may have reverted while workers still run the new version or a one-off job continues executing. List all in-scope workloads and inspect each type:

- Deployments/ReplicaSets or equivalent workloads.
- StatefulSets, DaemonSets, and specialized instances.
- Workers, consumer groups, and schedulers.
- CronJobs/running jobs or jobs spawned by the new release.
- Sidecars, init containers, agents, and proxy images if changes affected them.
- Functions, tasks, or services running outside the cluster yet participating in the journey.

Check both desired state and actual state. Desired manifests may have reverted while a Pod remains unreplaced; conversely, Pods may run the right image while the Deployment controller still sits in an incomplete rollout state.

### Verifying Signatures, Origin, and Integrity

If the organization requires image signing or artifact attestation, verify signatures and provenance for the exact running digest. Confirm the artifact comes from a trusted pipeline/repository, was built under an approved process, and was not replaced out-of-band. If an old artifact was revoked due to a security vulnerability, do not bring it back solely because it was once stable; assess security risk and choose a forward fix or another safe release.

SBOMs and dependency metadata reveal what components an old artifact contains. However, an SBOM alone does not prove an artifact is vulnerability-free or approved; it is one piece of evidence combined with policies and scan results.

### Checking Rollout Status and Leftover Old Instances

For Kubernetes, read-only commands can help verify rollout status and declared images:

```bash
kubectl rollout status deployment/orders-api -n production
kubectl get deployment orders-api -n production -o wide
kubectl get pods -n production -l app=orders-api -o wide
kubectl get pods -n production -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\n"}{end}'
```

These commands illustrate how to inspect status and declared images. To verify actual executed content, inspect container `imageID` values and match digests; image/tag names in Pod specs are insufficient. Exact syntax and permissions depend on cluster, namespace, and kubectl version.

For other platforms, use corresponding management tools to retrieve runtime image digests, package versions, or deployment revisions. Avoid placing tokens, credentials, or secret-bearing output into incident reports.

## Verifying Configuration After Rollback

The right artifact can still misbehave if configuration is incompatible. Rollback often requires restoring a configuration set consistent with the artifact, yet not every configuration value should revert. For example, a secret rotated for security reasons may need to remain on its new version; reverting to the old secret could expose credentials or break authentication.

### Distinguishing Declared Configuration from Effective Configuration

A config value can originate from multiple sources: manifests, Helm values, environment variables, ConfigMaps, Secrets, external config services, feature flag platforms, cloud parameter stores, or code defaults. Identify the authoritative source and precedence order.

After rollback, verify:

- Config revision or version of the target release.
- Effective values of critical parameters, not merely config files in a repository.
- Secret/Key Vault/parameter version references and read permissions.
- Feature flags, rollout rules, targeting, and kill switch states.
- Timeouts, retries, connection pools, concurrency, and dependency endpoints.
- Database URLs/schema expectations, broker topics, cache namespaces, and API endpoints.
- Network policies, ingress, service mesh, TLS policies, and certificate references if changed.
- Region/tenant or environment configs that may be updated independently.

If the application exposes an authorized effective-configuration endpoint or diagnostic tool, use it under approved permissions. Never dump full configuration to logs since it may contain secrets. Compare using hashes, versions, key names, and sanitized values; for secrets, verify reference/version and authentication checks rather than reading or copying secret values.

### Feature Flags and Rollout State

Feature flags can exist independently of artifacts. Rolling back a binary does not automatically turn off flags enabled in a remote management system. An old version might not recognize a new flag or might apply different default behavior.

Verify:

- Which flags are enabled/disabled per cohort or tenant.
- Whether targeting rules or percentage rollouts remain active.
- Whether flags are cached and subject to sync lag.
- Whether kill switches work and have assigned owners.
- Whether new flags must be set to states compatible with the old artifact.

Do not turn off every feature flag reflexively. Change only flags tied to the incident root cause or version contract, and log who made the decision along with the timestamp.

### Secrets, Keys, and Certificates

Secret rotation can happen independently of releases. Before rolling back secret references, check whether old keys/certificates remain valid and unrevoked. If a new secret was issued to respond to a leak, continue using the new secret and verify the old application version supports it.

Never store secret values in diffs, screenshots, or reports. Suitable evidence includes secret version IDs, mount status, handshake results, or authentication checks that do not reveal credentials. For certificates, verify chains, hostnames, expiration dates, trust stores, and process reload capability.

### Config Drift and External Update Sources

A controller or external config service might automatically sync new values back after a rollback. For example, a GitOps controller reapplies a newer commit, an autoscaler or policy controller updates resources, or a feature flag service retains newer rules. Identify the controlling source and update desired state properly; patching runtime directly may only have temporary effect.

After rollback, compare desired state against actual state and check for drift. Ensure pipelines or controllers do not automatically redeploy the rolled-back release. If reconciliation must be paused, follow platform procedures, recording owner and re-enablement conditions.

## Verifying Data After Rollback

This is typically the highest-risk area. An old binary can redeploy in minutes, while data written by the new version already exists and may be incompatible. Application rollback does not automatically reverse committed transactions, schema migrations, messages, files, or external side effects.

### Assessing Data State Before Making Changes

Before selecting a remediation path, gather:

- Current migration/schema version and history of applied migrations.
- Columns, tables, indexes, constraints, enums, and data types used by the new version.
- New data created or updated since rollout began.
- Committed transactions, in-flight transactions, and requests with unknown outcomes.
- Published events, acknowledged messages, consumer offsets, and backlogs.
- Caches, search indexes, materialized views, object storage, and derived data.
- External side effects such as payments, emails, webhooks, or partner actions.
- Available backups, snapshots, transaction logs, and recovery points.

If risk exists of ongoing bad writes, pause writers, consumers, or side-effect-producing flows per runbook. Never delete data or execute down migrations before knowing the exact state and securing evidence preservation.

### Distinguishing Schema Rollback and Application Rollback

Schemas typically evolve via an expand-contract strategy. Additive migrations like adding nullable columns or new tables can usually stay intact during binary rollback, provided the old version is unaffected. Destructive migrations like dropping columns, changing types incompatibly, or altering semantics can prevent the old version from running.

| Schema State | Typical Handling Approach | What Must Be Verified |
|---|---|---|
| Schema expanded additively only | Keep new schema and roll back application if old version is compatible | New columns/fields do not break old app inserts, queries, ORMs, triggers, or constraints |
| Backfill partially completed | Keep new data, continue, or pause backfill depending on state | Backfill is idempotent, old/new data do not diverge, and old app reads current data |
| New version dual-writing | Identify authoritative source and state of both records | Partial failures, mismatches, retries, and reconciliation |
| Destructive migration applied | Do not default to running down migration; evaluate forward fix or controlled restore | Lost data, reverse conversion, backups, post-migration transactions |
| New data uses enums/formats old app cannot parse | May need data conversion or deploying an adapter/forward fix | Record scope, semantics, remaining messages, and consumers |
| Database restored to earlier point | Verify data loss and synchronize related systems | RPO, user-confirmed transactions, events/objects/queues, and reconciliation |

Never execute a down migration merely because the migration framework provides a `down` function. A down migration can drop new columns or data, cannot recover lossy transformations, and can break instances still running the new version. If a schema is additive and compatible, keeping it is usually safer than hastily reversing it.

### Verifying Data Integrity

After rollback, pick checks matching the business domain and data types:

- Pre/post record counts per table, tenant, partition, or time window.
- Null counts, duplicate keys, orphan records, and constraint violations.
- Business totals/aggregates, such as order totals or transaction sums per period.
- Parent-child record relationships and lifecycle states.
- Sequences, ID generators, version numbers, and optimistic locks.
- Timestamps, timezones, ordering, and migration status.
- Whether new records created by the rolled-back release can be read accurately by the old version.
- Invariants such as "one request creates exactly one transaction" or "each event has one final outcome."

Do not check row counts alone. A dataset can preserve row counts while values or relationships are corrupted. Run verification queries endorsed by business owners and compare against reliable baselines.

### Verifying Events, Queues, and Consumers

Rolling back workers or producers requires inspecting message schemas, emitted events, and consumer offsets. New messages may still sit in queues, retry topics, or DLQs after producers/consumers revert to the old version. If old consumers cannot parse new messages, backlogs will keep failing even once the API stabilizes.

Verify:

- Producer versions and schema versions emitted during the release window.
- Consumer groups, offsets, lag, and message age.
- Whether messages were acknowledged before outcomes committed.
- Whether DLQs and retry queues hold incompatible new payloads.
- Whether old consumers can replay them, an adapter is needed, or messages must be transformed.
- Whether events could be re-emitted or processed twice; whether idempotency/deduplication remains effective.

Never purge queues to clear errors without identifying which messages might be lost. If incompatible messages must be quarantined, preserve evidence and establish controlled replay/transformation procedures.

### Verifying Caches, Search Indexes, and Object Storage

Caches may hold objects written by the new version that the old version cannot deserialize or misinterprets. Invalidating new namespaces/versions or using compatible readers may be needed, though mass cache invalidation can cause a cache stampede. Plan warm-up and load throttling.

Search indexes and materialized views may contain new schemas. Determine whether they can be rebuilt from the authoritative database or require mapping conversions. For object storage, verify formats, metadata, versioning, and newly written files. Never delete objects solely because they were created in the new release; they may be valid data the old version still needs.

### External Side Effects and Indeterminate Transactions

Rollback cannot recall a completed payment, sent email, or delivered partner webhook. If requests timed out at the caller, verify the outcome at the authoritative system before retrying. Use idempotency keys, transaction references, outboxes/inboxes, and business compensation workflows.

When transactions have indeterminate status, route them to a reconciliation queue or investigation workflow; never automatically recreate orders simply because the old version does not see a record. Compensation must be approved and audited, as it typically creates new balancing entries rather than erasing history.

## Choosing Between Keeping Data, Transforming, and Restoring from Backup

Once state is assessed, three paths commonly apply depending on compatibility and business impact.

### Keep Data and Roll Back Binary

Suitable when new schemas/data remain compatible with the old version. For instance, the schema was only expanded, old columns remain, and new data does not violate old app assumptions. This generally minimizes data loss.

Before selecting this path, prove the old app can read and write current data, old workers handle existing messages, and no feature flags or configs cause misbehavior. If needed, keep the new schema while disabling new features.

### Reverse Transformation or Forward Recovery

Reverse transformation works when a deterministic, lossless data conversion exists and has been tested. If new data cannot be represented in the old schema, a forward fix may be required: deploy a patched version understanding both formats, convert data to a canonical state, and continue operating.

Forward recovery is often safer when new data has already been exposed to users or external systems. However, it requires a new artifact, compatibility testing, and a separate release decision. Never label a forward fix as a rollback; log the exact action so incident timelines and audits remain accurate.

### Restore Data from Backup or Point-in-Time Recovery

Choose this only when clear evidence shows current data is corrupted or cannot be used safely. Restoring can lose transactions committed after the recovery point and create drift across messages, objects, payment providers, and downstream systems. Prior to execution, determine actual RPO, data loss scope, business approver, and replay/reconciliation plans.

Restoring a production database is a high-impact operation. Follow runbooks, change/incident authority, preserve evidence, and verify backup restorability. Never restore solely to revert a schema if keeping a compatible schema or executing a forward fix is safer.

## Post-Rollback Verification Sequence

The workflow below assumes rollback has been decided and initiated. Steps may adapt to the platform while keeping the core logic intact: verify runtime and configuration, safeguard data, then reopen traffic under control.

```mermaid
flowchart TD
    A[Rollback action completed] --> B[Reconcile release ID and artifact digest]
    B --> C[Check all APIs, workers, jobs, and instances]
    C --> D[Reconcile config revision, secret references, and feature flags]
    D --> E[Assess schema, migrations, and generated data]
    E --> F[Check queues, caches, indexes, and side effects]
    F --> G[Run integrity checks and business smoke tests]
    G --> H{Guardrails and invariants met?}
    H -- Yes --> I[Reopen traffic incrementally]
    H -- No --> J[Maintain traffic limits, investigate, or forward recovery]
    I --> K[Monitor SLIs/SLOs and post-rollback reconciliation]
    J --> K
    K --> L[Record evidence, findings, and incident closure decision]
```

### Step 1: Ensure State Is Controlled

If the incident is still unfolding, hold traffic at safe levels, stop rollouts, and prevent pipelines from auto-redeploying the faulty version. Pause writers, consumers, or jobs risking further incompatible writes per runbook. Never shut down components indiscriminately; isolate the specific flows causing impact.

Record the incident ID, timestamps, before/after releases, decision-maker, executed commands or actions, and traffic scope. Preserve logs, traces, deployment events, and data state needed for investigation.

### Step 2: Verify Artifacts and All Workloads

Reconcile runtime digests against the release record. Inspect APIs, workers, schedulers, migration jobs, sidecars, and related workloads. Confirm no unexpected new instances or old jobs continue running. Check readiness, restart counts, and rollout controller stability.

If a workload cannot roll back simultaneously, document its running version, rationale, compatibility, and owner. Do not mark verification complete if only the main API reverted while workers still write in the new format.

### Step 3: Verify Effective Configuration

Reconcile config revisions against the target release. Verify dependency endpoints, database schema expectations, feature flags, timeouts/retries, connection pools, TLS, and secret references. Confirm external controllers do not reapply rolled-back configs or artifacts.

For secret/certificate changes triggered by security incidents, prioritize the current approved security state. Never restore a revoked credential merely to match an old release's configuration.

### Step 4: Assess and Verify Data

Inspect migration history, data written by the new version, indeterminate transactions, backfills, dual-writes, and invariants. Decide whether to keep the schema, transform data, forward fix, or restore from backup based on evidence and authority. While data remains unverified, restrict traffic or side-effect-producing functions.

Inspect queues, caches, indexes, object storage, and downstream systems. Ensure old consumers understand queued messages and will not replay unintended side effects. If reconciliation is needed, record counts and states of pending records.

### Step 5: Run Technical and Business Checks

Execute smoke tests along actual production access paths, starting within a safe scope. Verify:

- Startup/readiness and connectivity to essential dependencies.
- Reading/writing data against the current schema.
- Critical business journeys and business invariants.
- Authentication, authorization, and TLS.
- Workers, queues, scheduled jobs, and consumer lag.
- Caches/indexes and read-after-write consistency.
- Idempotency, retries, and handling of indeterminate requests.

Smoke tests must avoid creating unauthorized real transactions. Use test tenants, reconcilable synthetic transactions, or appropriate sandbox mechanisms. If production transactions must be executed, identify the approver, tagging method, and post-test cleanup.

### Step 6: Reopen Traffic Under Control

Increase traffic only after artifact, config, and data checks pass defined criteria. Reopen by cohort, region, or small percentages and ramp gradually. Monitor error rate, latency, availability, business success, retries, queue age, saturation, and SLOs. If metrics degrade or data mismatches appear, stop expanding and return to a safe state.

Do not treat a few successful requests as full proof. Choose observation durations based on traffic, job cycles, and fault rarity. A bug appearing only in daily batches needs targeted testing or observation over an appropriate cycle.

### Step 7: Reconcile and Close the Incident

Reconcile transactions from the incident window, messages, payment references, events, and converted records. Document discrepancies, records needing manual intervention, and owners. Update release status, migrations, config revisions, dashboards, runbooks, and action registers.

Close the incident only when service recovery criteria pass and critical data is verified or has an authorized backlog remediation plan. A "rollback complete" status must specify scope, such as application rollback complete, data reconciliation pending; avoid vague overall statuses that hide open work.

## Guardrails and Post-Rollback Confirmation Criteria

Define criteria prior to rehearsals or releases rather than adjusting them after seeing outcomes. Criteria can be structured into four groups:

| Group | Example Criteria | Evidence |
|---|---|---|
| Artifact/runtime | Exact digest; all in-scope workloads run target version; stable rollout | Release manifest, runtime image IDs, deployment status |
| Configuration | Right config revision; valid secret references; compatible flags and endpoints | Config versions, sanitized effective configs, auth/TLS checks |
| Data | Schema supported by target version; invariants pass; mismatches within tolerance | Migration ledger, integrity queries, reconciliation reports |
| Service behavior | Readiness, smoke tests, SLIs/SLOs, and business KPIs pass within observation window | Dashboards, synthetic tests, traces, business confirmation |

Base numerical thresholds on service SLOs and baselines. Never apply one generic error rate or observation duration to every system. If telemetry is missing or data cannot be checked, mark status as insufficient evidence rather than passing by default.

### Example Criteria for a Transactional API

- All API replicas run the selected approved artifact digest.
- Worker consumers reverted to a compatible version; no unapproved migration jobs remain.
- Database endpoint, connection pool, and feature flag configs match the right revision.
- Current schema is supported by the application version; legacy columns remain intact if needed by the old app.
- Zero duplicate transactions by idempotency key within the inspection window.
- Totals of succeeded, failed, and pending transactions reconcile with source systems.
- Queue age and DLQ counts do not climb abnormally; new messages are processed by consumers.
- Availability/latency SLIs and business success rates return to approved bounds.
- Zero unexpected side effects from smoke tests or leftover workers.

These illustrate criteria types, not default threshold values. Business and technical owners must define baselines, measurement windows, and data scopes for real systems.

## Post-Rollback Verification Runbook

Runbooks must enable on-call responders to follow steps under high pressure without relying on the release author. Minimum contents:

1. Rollback activation criteria and authorized decision-makers.
2. Target release ID, artifact digest, and config revision.
3. Inventory of workloads to check, including APIs, workers, jobs, and dependencies.
4. Data sources to verify image digests and rollout status.
5. Sources of effective configuration, feature flags, and secret references to check.
6. Migration/schema state and pre-reviewed integrity queries.
7. Queues, caches, indexes, objects, and downstream systems to reconcile.
8. Safe smoke tests and business validators.
9. Guardrails, observation windows, traffic reopening criteria, and stop conditions.
10. Procedures for data mismatches, indeterminate transactions, and restores if needed.
11. Contacts for database, security, platform, product, and vendors.
12. Templates for timelines, evidence, per-step statuses, and incident closure.

Runbooks must distinguish read-only commands from state-changing commands. Destructive commands like dropping/restoring databases, purging queues, flushing broad caches, or running down migrations require scope warnings, approvals, and pre-execution checks. Keep secrets out of command histories and incident logs.

## Post-Rollback Observation

Monitor at least these signals, segmented by release version, workload, and dependency where applicable:

- Instance counts by artifact digest and config revision.
- Restarts, readiness failures, rollout status, and startup errors.
- Request rates, error rates, latency percentiles, and availability.
- Business success rates, duplicate transactions, pending/reconciliation counts.
- Database errors, query latency, connection pools, locks, and replication lag.
- Migration/backfill status and dual-write mismatches.
- Queue depth, oldest message age, consumer lag, retries, and DLQs.
- Cache hits/misses, deserialization errors, invalidations, and rebuild load.
- Authentication/TLS failures, token validation, and secret access errors.
- Dependency quotas, circuit breakers, retry amplification, and saturation.
- Log/trace completeness and alert delivery.

Compare against pre-incident baselines and previous stable releases. An aggregate metric can mask faults affecting only one tenant, region, or endpoint. Keep dashboards filterable by version and cohort.

### Observation Duration

Observation duration must span the impacted behavior types. High-traffic APIs can use request counts and shorter windows for initial evaluation. Periodic jobs, reconciliations, or long-retention messages require checking across corresponding cycles. Rare bugs require supplemental tests, data reconciliation, or synthetic scenarios rather than waiting indefinitely.

Define two distinct milestones: when traffic may expand and when the incident may close. These can differ if the application has recovered while data reconciliation or follow-up actions remain active.

## Verification Result Report

Reports must let reviewers see which components reverted, actual current state, whether data is safe, and what remains open.

| Field | Contents |
|---|---|
| Incident/rollback ID | Incident and rollback attempt identifiers |
| Service/release | Service, faulty release, and target release |
| Artifact | Digest, build ID, and verified runtime workloads |
| Configuration | Revisions, feature flags, and secret references checked |
| Data state | Schema/migration version, transaction window, integrity, and reconciliation |
| Other workloads | Workers, schedulers, consumers, jobs, and sidecars |
| Traffic | Traffic scope, cohort/region, and reopening timestamps |
| Validation | Smoke tests, business tests, SLIs/SLOs, and observation window |
| Decision | Pass, pass with gaps, fail, or inconclusive |
| Open actions | Findings, owners, deadlines, and closure criteria |
| Approvals | Decision-makers for rollback, data actions, and reopening traffic |

Never mark `PASS` if only the artifact matches while data checks have not run. Domain-level statuses can be used, such as `ARTIFACT=PASS`, `CONFIG=PASS`, `DATA=PENDING`, `SERVICE=LIMITED`; overall status must reflect those limitations.

### Result Classification

| Result | Meaning | Action |
|---|---|---|
| Pass | Artifact, config, data, and service behavior within verified scope meet criteria | Reopen traffic per plan and finalize records |
| Pass with gaps | Service operates, yet conditionally accepted findings remain | Limit features/traffic if needed; assign owners and deadlines |
| Fail | Wrong artifact/config, inconsistent data, or critical journeys fail | Hold traffic in a safe state, escalate, and execute recovery/forward fix |
| Inconclusive | Insufficient telemetry, permissions, or data to conclude | Do not expand traffic; gather missing evidence and re-verify |

## Example: Rollback After an Additive Migration and New Feature

An Orders API release adds a `display_name` column, backfills data, and turns on a feature flag for a tenant subset. During canary, the team spots rising error rates when new workers process events. The release manager decides to roll back the application to the previous version.

Before rolling back, the team confirms the migration only added a nullable column, legacy columns remain intact, and the old version ignores new columns. They pause producers emitting new events and let workers drain. Traffic shifts back to the old API.

After rollback, the team:

1. Reconciles digests of every API replica against the stable release.
2. Checks workers, consumers, and jobs; prevents old workers from receiving new-schema events until readability is verified.
3. Reverts the feature flag to a state compatible with the old version, while keeping rotated secrets since old credentials were revoked.
4. Checks the migration ledger and confirms the expanded schema stays intact; does not run down migrations.
5. Reconciles record counts having `display_name`, legacy values, and records updated during backfill.
6. Inspects queues, DLQs, and emitted events; routes incompatible messages into a controlled processing flow.
7. Runs smoke tests creating/looking up orders with a test tenant, verifying idempotency and transaction totals.
8. Reopens traffic by cohort, tracking business success, error rates, queue age, and database latency.

The result may be application rollback complete while data reconciliation remains open. The team closes the incident only once messages are properly processed or quarantined, transactions reconcile, and service criteria pass. The new column can remain until a later release completes contraction.

This example shows that rollback does not need to revert every component to its exact prior physical state. What matters is achieving a compatible, consistent, controlled state backed by evidence and accountable owners.

## Checklist and Verification Record Template

The following YAML illustrates how to record post-rollback verification results. It is not a mandatory schema for a specific tool.

```yaml
rollback_verification:
  incident_id: "INC-0000"
  service: "orders-api"
  target_release: "2026.11.4"
  artifact:
    expected_digest: "sha256:approved-digest"
    verified_workloads:
      - "orders-api"
      - "orders-worker"
    runtime_digest_match: true
    signature_verified: true
  configuration:
    revision: "config-revision-reference"
    feature_flags_checked: true
    secret_references_valid: true
    effective_config_review: "passed"
  data:
    schema_version: "schema-expand-v13"
    migration_state_reviewed: true
    integrity_checks: "passed"
    reconciliation: "pending"
    destructive_restore_performed: false
  service_validation:
    smoke_test: "passed"
    business_validation: "passed"
    slo_observation: "in-progress"
  decision:
    status: "pass-with-gaps"
    traffic_scope: "limited-cohort"
    open_actions:
      - id: "ACT-001"
        owner: "data-platform-owner"
        due: "YYYY-MM-DD"
        exit_criteria: "Queue and transaction reconciliation complete"
```

IDs, digests, versions, and results in this example are placeholders. Real records must use values from release records and verified evidence. Never include secret values or personal data in verification files.

## Integration into Operational Readiness Review

ORR must verify upfront that the organization can verify rollbacks, not merely run rollback commands. Reviewers should inspect:

1. Do release records contain artifact digests, build provenance, and config revisions of stable versions?
2. Is there a complete inventory of APIs, workers, schedulers, consumers, and jobs needing rollback?
3. Can effective configuration, feature flags, secrets, and certificates be inspected without exposing sensitive values?
4. Is there a compatibility matrix for old apps against new schemas/data?
5. Are destructive migrations and rollback boundaries defined?
6. Are queries or tests available to check data invariants, duplicates, orphans, and indeterminate transactions?
7. Are queues, caches, indexes, objects, and external side effects covered by verification plans?
8. Does a runbook distinguish traffic rollback, application rollback, data restore, and forward recovery?
9. Are traffic reopening criteria, observation windows, and approvers clear?
10. Can evidence be stored per artifact/config/data/service domain with open findings tracked?

Evidence can include release manifests, image digests, signature/provenance results, config revisions, deployment statuses, migration ledgers, integrity reports, reconciliation results, queue/DLQ reports, smoke tests, SLI/SLO dashboards, and incident timelines. Evidence must match the exact release, environment, timestamp, and scope.

If the team can roll back binaries yet cannot determine whether the old version can read current data, that is a readiness gap. Add compatibility tests, restore drills, or forward-recovery plans before considering rollback procedures complete.

## Post-Rollback Verification Checklist

- [ ] Recorded target release, artifact digest, config revision, and desired data state.
- [ ] Runtime digests of all workloads match the approved artifact.
- [ ] In-scope APIs, workers, schedulers, consumers, migration jobs, and sidecars were checked.
- [ ] No active rollout or controller is redeploying the faulty version.
- [ ] Signatures/provenance verified when required by policy; artifact is not revoked for security reasons.
- [ ] Effective configuration and feature flags are compatible with the target artifact.
- [ ] Secret, key, and certificate references are valid; no revoked credentials were restored.
- [ ] Migration/schema state inspected; no reflexive destructive down migrations executed.
- [ ] New data, backfills, dual-writes, and indeterminate transactions evaluated.
- [ ] Integrity checks cover business invariants, duplicates, orphans, and data relationships.
- [ ] Queues, retry topics, DLQs, consumer offsets, caches, search indexes, and object storage addressed.
- [ ] External side effects reconciled using authoritative references and idempotency.
- [ ] Smoke tests and business validations passed within a safe scope.
- [ ] SLIs/SLOs, retries, saturation, and queue age tracked by release/workload.
- [ ] Traffic expanded only when guardrails pass and an approver signs off.
- [ ] Reports clearly state passing items, pending items, owners, deadlines, and incident closure criteria.

Non-applicable items require a rationale. Passing items require evidence; `PENDING` must not flip to `PASS` merely due to absence of alerts. If data reconciliation or incompatible consumers remain, explicitly state traffic/feature restrictions and accountable owners.

## Common Mistakes

- **Checking only version strings:** tags can point to different artifacts. Reconcile immutable digests and runtime image IDs.
- **Rolling back only the API:** new workers, schedulers, or jobs may keep writing data. Check all workloads participating in the journey.
- **Trusting desired state as actual state:** old Pods or controllers may still be running. Check runtime instances and rollout status.
- **Restoring all old configurations:** secrets may have rotated or security policies changed. Verify per config group and retain current secure credentials.
- **Overlooking feature flags:** flag services run independently of binaries and may keep enabling new logic. Verify targeting and effective state.
- **Running down migrations immediately after application rollback:** risks deleting new data or breaking still-running instances. Evaluate schema compatibility and rollback boundaries first.
- **Assuming old binaries mean old data:** data written during the new release persists. Check invariants, messages, and side effects.
- **Checking row counts only:** misses wrong values, duplicates, and broken relationships. Verify business invariants and reconciliation.
- **Purging queues/DLQs to clear errors:** risks losing valid work. Quarantine, transform, or replay under control.
- **Restoring backups without accounting for new transactions:** loses committed data and drifts from external systems. Assess RPO, replay, and business approval.
- **Opening 100% traffic immediately after smoke tests:** faults may surface only under real load or job cycles. Ramp in steps and monitor full scope.
- **Reporting rollback complete while steps remain pending:** misleads handover recipients. Report artifact, config, data, and service behavior separately.
- **Failing to preserve evidence:** makes it hard to tell what was verified and why traffic reopened. Store digests, revisions, query results, timelines, and approvals.

Reliable rollback ends with a provable state: the right artifact is running, effective configuration is compatible, data and dependent flows are consistent, business journeys work, and SLIs/SLOs return within acceptable bounds. When every domain has explicit criteria, evidence, and owners, teams can reopen traffic under control and hand over the service knowing accurately what recovered and what work remains.
# Verifying Artifacts, Configuration, and Data After Rollback

Rolling back a release returns a service to a safe state only when the running version, effective configuration, and data read/written by that version remain mutually compatible. A deployment controller reporting rollout completion or an image tag reverting to an earlier version is not enough to conclude rollback succeeded. A pod might run the wrong image digest, a replica might keep new config, a migration might have irreversibly altered schemas, or queues might still hold events emitted by the faulty version. Without verifying these layers, failures can reappear once traffic reopens completely.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, release and rollback workflows must link to evidence covering artifacts, configuration, data, runtime health, and business outcomes. This lesson guides how to identify a reliable rollback target, verify the actually deployed artifact, reconcile configuration and secrets, evaluate schema/data state, check queues and side effects, and confirm service recovery against SLIs/SLOs. The goal is for on-call responders to prove the post-rollback system runs the exact version, uses the right config, preserves data integrity, and satisfies user journeys.

## 1. When Is a Rollback Complete?

Rollback returns one or more components to a known-safe version or state after discovering a new release causes unacceptable faults or risks. Rollback scope may cover application artifacts, configuration, infrastructure, schemas/data, feature flags, workers, consumers, and external integrations.

Do not conflate the following states:

1. **Rollback requested:** the decision to roll back has been made.
2. **Deployment reverted:** the controller reapplied the desired deployment config or version.
3. **Runtime converged:** all relevant replicas/workers run the expected artifact and configuration.
4. **Compatibility verified:** the old version is compatible with current schemas, data, events, dependencies, and configuration.
5. **Service recovered:** health checks, traffic, and critical business journeys operate within acceptable thresholds.
6. **Operationally closed:** backlogs, jobs, alerts, incident records, and temporary privileges are resolved; evidence and handover are complete.

A rollback is operationally complete only after relevant conditions are checked and authorized personnel accept the outcomes. Some features may need to stay in degraded mode or traffic limits while data and queues are processed.

```mermaid
flowchart TD
    A[Rollback decision] --> B[Identify approved target]
    B --> C[Deploy compatible artifact and config]
    C --> D[Verify digest and runtime across all replicas]
    D --> E[Inspect schemas, data, queues, and side effects]
    E --> F[Smoke tests / synthetic journeys]
    F --> G[Monitor SLIs/SLOs and dependencies]
    G --> H{Recovery criteria met?}
    H -->|No| I[Hold traffic limits, investigate, and recover]
    I --> E
    H -->|Yes| J[Expand traffic under control]
    J --> K[Reconcile, store evidence, and hand over]
```

## 2. Preparing a Reliable Rollback Target

Before verifying post-rollback state, know the exact target to revert to. "Previous version" may be ambiguous when multiple builds, hotfixes, retagged images, or code-independent config changes exist.

### 2.1. Identifying Artifact Identity

Rollback targets should be identified using immutable or verifiable metadata, such as:

- Repository/package/image name.
- Version or release ID.
- Immutable digest/checksum, e.g., SHA-256 or OCI image digest.
- Source commit and build/run ID.
- Registry/repository location and platform/architecture if applicable.
- Build provenance, signer identity, and signature if supported by the pipeline.
- SBOM or link to the artifact's SBOM.
- Test results, security scans, and approvals bound to the exact digest.

Tags like `stable`, `previous`, or `1.4.2` aid lookup yet can be altered or point to different artifacts if registries do not lock tags. Before executing rollback, match the digest against approved release records or manifests. Never pull images from local machines or unknown registries simply because the tag name matches the target.

### 2.2. Checking Provenance and Integrity

If the organization uses artifact signatures or provenance attestations, verify signer, subject digest, build workflow, and policy. A valid signature proves the artifact matches the signing identity under trust policy; it does not prove the application is compatible with current data.

Verify:

- The artifact digest in the release record matches the pulled/deployed digest.
- Signatures/attestations pass policy and come from trusted signers.
- The artifact is pulled from an authorized registry/repository.
- SBOM, vulnerability/license evidence, and approvals match the exact digest.
- The artifact was not replaced or retagged out-of-band.
- Runtime executes the same digest as the target, not merely the same tag/version.

### 2.3. Checking Target Availability

A target may be right yet undeployable if the image was garbage-collected, the package was deleted, the registry is unreachable, or runtime base dependencies changed. Before production release, retain artifacts across the rollback window and verify deployment identity access permissions.

### 2.4. Rollback Manifest

Release records should link artifacts with config revisions, schema compatibility, feature flag states, and dependency constraints. Example:

```yaml
rollback_target:
  release_id: checkout-2026.12.01.3
  artifact:
    image: registry.example.internal/checkout
    digest: sha256:approved-immutable-digest
    source_commit: 4f82a1c
    build_id: build-18421
    signature_reference: attestations/checkout-18421
  configuration:
    revision: checkout-prod-config-72
  compatibility:
    database_schema_min: 41
    database_schema_max: 44
    event_schema_versions:
      - 3
      - 4
  feature_flags:
    new_checkout_flow: false
  approved_by: release-owner
```

This structure is illustrative. Digests, revisions, schema ranges, and flag states must come from actual release manifests. Never infer targets from tag names alone.

## 3. Verifying Artifacts After Rollback

Once the deployment controller reports completion, verify desired state and actual state on every workload serving traffic or processing data.

### 3.1. Checking Desired State vs. Actual State

Reconcile:

- Which target Deployment/StatefulSet/Job or service definitions reference.
- Actual image digest on every container/pod.
- Desired, ready, available, and terminating replica counts.
- Whether workers, schedulers, consumers, and cron jobs run compatible artifacts.
- Whether init containers, sidecars, plugins, or agents have dependent versions requiring alignment.
- Whether nodes/platforms/architectures and runtime requirements are compatible.
- That no unexpected old or new replicas still receive traffic.

Do not inspect only one sample pod when services span zones, regions, or pools. Use inventory/runtime APIs to verify all replicas; if sampling, state clear rationale and boundaries.

### 3.2. Kubernetes Verification Examples

The following commands illustrate how to inspect state. Replace namespaces, deployments, and container names with values from your authorized environment:

```bash
kubectl -n production get deployment checkout -o wide
kubectl -n production get pods -l app=checkout -o wide
kubectl -n production get pods -l app=checkout \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
```

`imageID` typically reflects the image pulled by runtime and may include the digest. Match this digest against the approved manifest. The `image` field in pod specs may still show a tag; looking only at tags does not prove actual image content.

Check rollout status and events:

```bash
kubectl -n production rollout status deployment/checkout
kubectl -n production describe deployment checkout
kubectl -n production get events --sort-by=.lastTimestamp
```

These commands are read-only; output may contain sensitive metadata, so store evidence under proper access controls and redact unnecessary details.

### 3.3. Checking Mixed Versions

During rolling deployments, multiple versions can coexist temporarily. That is safe only when versions are compatible by design. After rollback, determine:

- Do any replicas still run the faulty version?
- Are any background workers or consumers not yet rolled back?
- Do load balancers/service discovery still route traffic to old endpoints?
- Do terminating old pods still process requests or messages?
- Do sessions or sticky routing keep users pinned to the old version?

If the faulty version cannot be fully eliminated yet, identify exact traffic scope and decide on throttling or draining. Never mark converged solely because ready replica counts reached target.

## 4. Verifying Configuration and Secrets After Rollback

Old code does not necessarily work with new configuration. Config can change independently, refresh at runtime, or pull from sources with different precedence orders. Rolling back an artifact without checking config can cause startup failures or unexpected behavior.

### 4.1. Reconciling Config Revisions

For each critical parameter, determine:

- Pre-release value/revision and currently effective revision.
- Authoritative config source: manifest, ConfigMap, secret manager, config service, environment, or command-line arguments.
- Precedence order across sources.
- Which parameters changed per release versus independent operational configs.
- Apply mode: runtime-dynamic, reload-required, or startup-only.
- Which replicas received the revision and when it took effect.
- Whether current configuration falls within the rollback artifact's compatibility range.

Do not automatically revert all old config if valid operational changes occurred post-release, such as rotated credentials or migrated dependency endpoints. Revert only to revisions known compatible after checking each key and dependency.

### 4.2. Checking Environment Variables and Secrets

Processes typically read environment variables at startup. Updating a config source without recreating processes leaves runtimes holding stale values. For mounted files, applications might not reload changes; for secret managers, processes or connection pools might cache old credentials in memory.

Verify:

- ConfigMaps/Secrets or config services reference the right revisions.
- New pods/containers picked up required startup-only values.
- Active secret versions are valid with read permissions intact.
- Certificates/trust bundles remain valid for old endpoints and clients.
- Secret values are never logged or captured in evidence.
- Connection pools/clients reloaded or recreated if credentials/endpoints changed.

### 4.3. Feature Flags and Runtime Switches

Feature flags can reside outside artifacts. When rolling back code, new flags or current flag states may be incompatible. Check flag states by environment/tenant, SDK refresh status, caches, and fallback behavior. Never toggle flags merely to mask faults without understanding business impact.

### 4.4. Configuration Verification Example

```yaml
post_rollback_config_check:
  artifact_release: checkout-2026.12.01.3
  config_revision: checkout-prod-config-72
  required_keys:
    payment.timeout:
      effective_revision: 72
      compatible: true
    database.endpoint:
      effective_revision: 74
      compatible: true
    checkout.new_flow:
      effective_value: false
      compatible: true
  secret_references:
    payment_api_credential:
      version: secret-version-18
      status: valid
  verified_replicas: 12
  pending_replicas: 0
```

This example shows configuration can span multiple revisions when keys are managed independently. In practice, rely on verifiable metadata sources and runtime signals; never record secret values.

## 5. Verifying Schema and Data After Rollback

This is typically the hardest part of rollback. Applications can revert to old code in minutes, yet schemas or data modified by a new release may no longer be compatible.

### 5.1. Distinguishing Application Rollback and Data Rollback

Application rollback changes only the artifact/runtime. It does not automatically reverse:

- Committed schema migrations.
- Data backfills or bulk updates.
- Emitted events already processed by consumers.
- Messages sent to partners.
- Executed transactions or side effects.
- Feature states or configs saved in external systems.

Never run down migrations or restore databases solely because the application rolled back. First identify what data changes occurred, old code compatibility, and the impact of reversing them.

### 5.2. Expand-and-Contract and Backward Compatibility

A safe migration strategy typically expands the schema first so both old and new code operate, then switches over and removes old structures in a subsequent release.

| Phase | Schema/Data | Application Version | Rollback Feasibility |
|---|---|---|---|
| Expand | Add compatible fields/tables/indexes without removing old structures. | Old code keeps running; new code can use new structures. | Generally easy to roll back application if compatibility was tested. |
| Dual compatibility | Dual-write/read or batched backfill may run. | Old and new coexist during rollout. | Must check drift, events, and idempotency before reverting. |
| Switch | Switch read paths or source of truth. | New code uses new structures. | Rollback must retain read/write support for old structures or use forward-fix. |
| Contract | Drop old fields/tables or drop old schema support. | Only new code is compatible with contracted schema. | Reverting to old code may be unsafe; requires forward-fix or planned restore/rebuild. |

If the new release already ran contraction migrations, old code may fail to start or corrupt data. Release plans must specify rollback boundaries prior to running contraction steps.

### 5.3. Checking Schema Compatibility

Reconcile:

- Current schema version against min/max schema versions supported by the old artifact.
- Whether required columns/tables/indexes/constraints still exist.
- Whether data types, nullability, defaults, and enums changed.
- Whether stored procedures, triggers, views, and permissions remain compatible.
- Whether database extensions or engine versions changed.
- Whether migrations partially committed or completed; what migration locks/history show.
- Whether old version read/write paths risk dropping new fields or overwriting new data.

Do not inspect only the migration history table. Inspect the actual schema and meaningful invariants. History tables might mark a migration complete while out-of-transaction backfills or operations remain unfinished.

### 5.4. Verifying Data After Rollback

Select checks appropriate to the data domain:

- Row counts by table/partition/status.
- Unique key, foreign key, and constraint violations.
- Null counts, orphan references, and duplicate detection.
- Quantity totals or monetary sums by currency and timeframe.
- Valid state transitions and non-regressing versions/sequences.
- Partition or key-range checksums/hashes where applicable.
- Reconciliation against systems of record or ledgers.
- Masked sample records and real read/write paths.

Compare against pre-release baselines or recorded checkpoints. If valid data changed afterward, do not expect every count to match the baseline identically; explain deltas via valid transactions and events.

### 5.5. Restore, PITR, or Forward-Fix?

| Option | When Appropriate | Risks to Assess |
|---|---|---|
| Keep schema/data intact | Expanded schema is compatible with old code. | Old code may ignore new fields; check write paths and consumers. |
| Forward-fix | Schema already contracted or new data must be preserved. | Requires releasing a compatible patch; may need traffic limits. |
| Down migration | Migration has designed and tested reversible operations. | May lose new data or fail to restore semantics. |
| PITR/restore | Data must return to a pre-release point or before corruption. | May lose valid transactions after recovery point; needs capture/replay and reconciliation. |
| Rebuild/replay | Read models/caches/projections can rebuild from canonical sources. | Requires event retention, idempotency, throughput, and schema compatibility. |

Data recovery decisions must involve data owners and service owners. Operators should never unilaterally restore an entire database without identifying which valid transactions will be lost or how to replay them.

## 6. Verifying Queues, Events, and Background Jobs

A new release may have emitted events, enqueued jobs, or written data in formats old consumers cannot parse. Reverting producers/consumers without inspecting backlogs can leave errors persisting after the API recovers.

### 6.1. Queue and Event Compatibility

Verify:

- Message schemas/versions produced by the faulty release.
- Whether old consumers can parse and process new messages.
- Queue depth, oldest message age, retry counts, and DLQs.
- Event ordering, partition keys, sequences, and duplicate handling.
- Whether offsets/consumer groups were reset, advanced, or rewound.
- Whether any events committed side effects prior to rollback.
- Whether replays could create duplicates or resend notifications/payments.

Never delete backlogs or reset offsets just to empty a queue without knowing business meaning. For incompatible messages, hold queues, pause consumers, route messages to quarantine/DLQs, or run compatible consumers during transition.

### 6.2. Background Jobs and Schedulers

Inspect crons, workers, scheduled tasks, and workflows:

- Which jobs ran under the new version?
- Are any partial jobs still running or holding locks/leases?
- Can jobs rerun safely?
- Do checkpoints and idempotency keys exist?
- Were schedules altered or double-triggered during rollback?
- Can old workers process records updated by the new version?

Pausing schedulers or workers may be necessary while assessing state, while preserving critical tasks and avoiding missed triggers. When resuming, inspect misfire/catch-up policies.

### 6.3. External Side Effects

Emails, SMS, webhooks, payments, fulfillments, or partner APIs do not automatically revert when applications redeploy. Log executed side effects and use idempotency/reconciliation/compensation per business contracts. Never resend all requests simply because rollback completed.

## 7. Verifying Runtime and Service Behavior

Once artifact/config/data compatibility is verified at the required level, confirm the application can serve traffic and satisfy user journeys.

### 7.1. Health Checks

Check startup, liveness, and readiness per platform semantics. Readiness must reflect ability to accept traffic; liveness should not overly depend on transient dependencies if that triggers mass pod restarts. Ensure health endpoints do not merely return HTTP 200 but verify essential dependencies per policy.

### 7.2. Smoke Tests and Synthetic Journeys

Execute representative checks post-rollback:

- Service accepts requests and returns valid responses.
- Login/authentication and basic authorization checks work.
- Critical data reads return accurate state.
- Execute a test/sandbox transaction or safe business flow.
- Call key dependencies and verify TLS/auth.
- Confirm events emit/consume properly if part of the journey.
- Confirm caches/read models do not serve wrong or excessively stale data.

Smoke tests need clear expected results and scope. Avoid executing operations creating real transactions or irreversible side effects without approval and test safeguards.

### 7.3. SLIs/SLOs and Guardrails

Monitor metrics before, during, and after rollback:

- Availability/success rate of critical journeys.
- Latency p50/p95/p99 and timeouts.
- Error rates by route, status code, and dependency.
- Traffic and throughput relative to baseline.
- CPU, memory, thread/connection pools, and saturation.
- Queue depth, oldest age, consumer lag, and DLQs.
- Database locks, query latency, replication lag, and connection health.
- Retry rates, circuit breaker states, and dependency quotas.
- Business invariants: orders, payments, inventory, or access states.

Do not conclude from a single metric. For instance, error rates may drop because traffic was blocked; inspect success rates on valid traffic and user journeys. Compare against baselines and defined SLOs, observing long enough to rule out short-term jitter.

### 7.4. Reopening Traffic Under Control

If supported by the architecture, reopen traffic in steps after verifying the target:

1. Canary or a small replica group receives small traffic.
2. Check health, errors, latency, dependencies, and business outcomes.
3. Increment traffic by predefined percentages.
4. Monitor SLIs/SLOs and stop criteria at every step.
5. Open fully only when guardrails stabilize and owners agree.

If rollback aimed to prevent critical faults, keep traffic low or stay in maintenance mode while inspecting data. Never let speed pressure skip safety checks.

## 8. Post-Rollback Verification Procedure

### Step 1: Record Decision and Scope

Record incident/change ID, rollback rationale, affected components, start time, decision-maker, and success criteria. Specify whether rolling back application, config, infrastructure, data, or a combination.

### Step 2: Select Target and Manifest

Look up the approved release record. Confirm artifact digest, source/build provenance, signatures, config revision, schema compatibility, and feature flag states.

### Step 3: Deploy Target

Execute per release runbook. Use valid deployment identities and registries. Hold traffic/capacity aligned with incident severity; do not expand before runtime converges.

### Step 4: Verify Runtime Artifacts

Reconcile desired state, image/package digests, versions, replicas/workers/jobs, and rollout status. Identify mixed versions, stale endpoints, or leftover old processes.

### Step 5: Verify Config and Secrets

Reconcile effective config revisions, precedence, startup/reload behavior, secret versions, certificates/trusts, and feature flags. Check across individual replicas or a well-founded scope.

### Step 6: Verify Schema and Data

Inspect schema compatibility, migration state, data invariants, baseline deltas, replication, and reconciliation. Choose forward-fix, down migration, or PITR only after assessing data loss and compatibility.

### Step 7: Verify Queues and Side Effects

Inspect event schemas, backlogs, consumer offsets, running jobs, DLQs, and external side effects. Pause/replay/compensate per runbook and business owner.

### Step 8: Run Smoke Tests and Synthetic Journeys

Verify functionality, permissions, dependencies, and business outcomes. Use test/sandbox data or controllable transactions.

### Step 9: Monitor Guardrails and Reopen Traffic

Compare SLIs/SLOs against baselines; inspect errors, latency, saturation, and business outcomes. Reopen traffic incrementally if all criteria pass; hold degraded mode if not.

### Step 10: Reconcile, Save Evidence, and Hand Over

Record final status, digest, config revision, schema/data checkpoints, queue states, test results, exceptions, and owners. Close the incident/change once criteria are satisfied and authorized personnel confirm.

## 9. Post-Rollback Stop Conditions

If any of the following occur, hold traffic limits or stop expansion to investigate:

| Category | Stop Signal | Action |
|---|---|---|
| Artifact | Runtime digest mismatches target or replicas still run faulty artifacts. | Stop rollout/traffic opening; inspect registry, scheduler, and workload inventory. |
| Configuration | Incompatible config revision/secret or replicas hold unintended differing effective configs. | Hold restricted traffic; verify source/precedence and reload/restart. |
| Schema | Old code cannot support current schema or migration is in an unknown state. | Halt writes; consult data owner and choose forward-fix/recovery. |
| Data integrity | Checksums/invariants/reconciliation diverge beyond tolerance. | Isolate affected flows; preserve evidence and investigate authoritative source. |
| Queue/event | Consumer parse errors, climbing lag, or replays causing duplicate side effects. | Pause consumers/replay per policy; preserve messages and checkpoints. |
| Security | Invalid signature, leaked secret, or abnormal access permissions. | Isolate principal, trigger security incident process. |
| Health | Readiness failures, crash loops, or essential dependencies unavailable. | Keep replicas out of traffic; investigate startup/config/dependencies. |
| SLI/SLO | Error/latency/availability breaches guardrails post-rollback. | Halt expansion, keep degraded mode, continue incident response. |
| Business | Order, payment, inventory, or access states are incorrect. | Pause related operations; reconcile against system of record. |
| Observability | Cannot determine digest, config revision, or data state. | Do not declare rollback complete; restore telemetry/diagnostics first. |

Stop criteria must specify metric/evidence source, scope, hold duration, owner, and resume conditions. Specific thresholds depend on service SLOs and policies; never default to generic examples.

## 10. Post-Rollback Evidence Register

| Category | Evidence | What Reviewers Must Verify |
|---|---|---|
| Rollback decision | Incident/change ID, timeline, approver, and scope. | Decision and accountable owner exist. |
| Artifact identity | Release manifest, digest, source/build ID, signature/provenance. | Target is identified and runtime runs exact artifact. |
| Runtime convergence | Replica/pod/worker inventory and actual imageID/digest. | No faulty workloads or unplanned mixed versions remain. |
| Configuration | Config revision, effective value metadata, secret versions, and flag states. | Configuration is compatible with artifact and uniform as required. |
| Schema compatibility | Schema version, migration history, and compatibility matrix. | Rolled-back code can safely read/write current schema. |
| Data integrity | Baseline deltas, invariants, checksums, reconciliation reports. | Data and business state stay within tolerance. |
| Queue/job | Queue depth/age, offsets, DLQs, running jobs, and replay records. | No uncontrolled backlogs or side effects exist. |
| Functional checks | Smoke tests, synthetic journeys, dependency tests. | Critical user journeys operate. |
| SLI/SLO | Pre/post-rollback dashboards and metrics. | Service recovered to targets and guardrails. |
| Operational closure | Runbook actions, alerts, owners, residual risks, and handover. | Next on-call has full context and findings are tracked. |

Each evidence record should include source, timestamp/timezone, environment, release/incident ID, scope, collector, reviewer, and limitations. Avoid including secret values, personal data, or backup dumps in evidence packages unless necessary; use metadata, aggregates, and masked samples.

### 10.1. Post-Rollback Verification Record Template

```yaml
post_rollback:
  incident_id: INC-2026-1201-01
  service: checkout
  environment: production
  target_release: checkout-2026.12.01.3
  artifact:
    image_digest: sha256:approved-immutable-digest
    runtime_replicas_verified: 12
    unexpected_replicas: 0
  configuration:
    revision: checkout-prod-config-72
    compatible: true
    secret_versions_verified: true
  data:
    schema_version: 43
    compatible_with_target: true
    integrity_checks: passed
    reconciliation: passed
  async_processing:
    queue_age_within_target: true
    dlq_reviewed: true
    replay_performed: false
  functional_checks:
    smoke_test: passed
    synthetic_checkout: passed
  service_health:
    error_rate_within_slo: true
    latency_within_slo: true
  verified_by: release-on-call
  reviewed_by: service-owner
  status: verified
```

This illustrates structure. Values must derive from real telemetry and tools; never mark `passed` without executing the corresponding check.

## 11. End-to-End Example: Rolling Back Checkout Service

Suppose a new Checkout Service release causes rising order creation errors. The release added a schema column, enabled a feature flag for the new checkout flow, and emitted `OrderSubmitted` version 4 events. Upon detection, the team decides to revert to the prior artifact.

### 11.1. Selecting Target

The team looks up the release manifest and confirms the old artifact's digest, build provenance, signature, compatible config revision, and supported schema versions. The artifact is pulled from the official registry; runtime digests are reconciled post-rollout.

### 11.2. Checking Schema

If the migration only added a nullable column while preserving old fields, the expanded schema can remain compatible with old code. If the new release renamed/dropped fields or converted data into a new format, old code may no longer run. The team inspects actual schema, migration history, and write paths before opening traffic.

### 11.3. Checking Configuration and Flags

The team confirms flag `checkout.new_flow` is turned off per policy, while keeping validly rotated Payment Provider credentials. Config revisions are verified key by key to avoid restoring an old revoked secret. New pods are recreated to pick up startup-only config.

### 11.4. Checking Events and Data

Queues may still contain `OrderSubmitted` version 4. Since old consumers understand only version 3, the team pauses affected consumers, preserves the backlog, determines compatibility, and runs compatible consumers or reviewed transformations. They check event IDs, duplicates, offsets, and side effects before resuming. Never reset offsets or delete messages to clear queues.

### 11.5. Verifying Recovery

Once digest/config/schema/queues pass verification, the team runs order-creation smoke tests in an appropriate test scope, checking sandbox payments, order states, inventory reservations, and notifications. Traffic opens gradually while monitoring error rates, latency, retries, database load, and business reconciliation. Once guardrails stabilize, the service owner confirms recovery and the team finalizes evidence.

## 12. Handover and Sustaining Rollback Capability

After rollback, update records so future incidents allow fast, accurate responses:

- Record faulty release, rollback target, digest, config revision, and timestamps.
- Save rollback triggers and impacted user scope.
- Record schema/data states and non-reversed migrations.
- Record queues/jobs/side effects paused, replayed, compensated, or pending.
- Update dashboards/alerts, runbooks, and compatibility matrices.
- Retain required artifacts and manifests throughout the rollback retention window.
- Confirm owners for findings, residual risks, and remediation deadlines.
- Revoke temporary privileges and check secrets/credentials for signs of exposure.
- Hold post-incident reviews and update release gates when needed.

Rollback targets must be tested periodically. An artifact may still exist yet no longer be compatible with current databases, configs, secrets, certificates, or dependencies. Rehearsals catch these gaps early before real incidents happen.

## 13. Acceptance Criteria for Post-Rollback Verification

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| RBV-ART-01 | Rollback target identified by approved release ID and immutable digest. | Release manifest, registry digest, and approval. |
| RBV-PROV-02 | Provenance/signature and artifact source satisfy policy. | Attestation/signature verification and signer identity. |
| RBV-RUN-03 | All replicas/workers serving relevant workloads run exact target; mixed versions explained. | Runtime inventory, imageID/digest, and rollout records. |
| RBV-CFG-04 | Effective configuration, secret versions, and feature flags are compatible with artifact. | Config revision/effective metadata and secret reference statuses. |
| RBV-SCH-05 | Current schema lies within compatibility range or has approved recovery/forward-fix. | Schema inspection, migration records, and compatibility matrix. |
| RBV-DATA-06 | Data invariants and reconciliation meet approved tolerances. | Checksums/aggregates, integrity tests, and business reconciliation. |
| RBV-ASYNC-07 | Queues, events, consumers, jobs, and side effects have clear state with no uncontrolled duplicate replays. | Queue/offset/DLQ records, job inventory, and replay/compensation evidence. |
| RBV-FUNC-08 | Critical smoke tests and synthetic journeys succeed. | Test results with timestamp, environment, and expected outcomes. |
| RBV-SLO-09 | SLIs/SLOs and guardrails stabilize across defined observation window. | Dashboards/metrics compared against baseline and SLO. |
| RBV-OPS-10 | Incident/change records, residual risks, owners, and runbooks updated. | Handover records, finding lists, and service owner approval. |

Specific thresholds depend on SLOs, data types, business contracts, and service architecture. Never mark passing solely because deployment commands succeeded or health endpoints returned 200. Evidence must match the exact production environment, release digest, config revision, and impacted data scope.

## 14. Common Mistakes

**Reverting to the same image tag and assuming the artifact is right.** Tags can change. Reconcile immutable digests and release manifests.

**Checking only deployment status.** Workers, crons, consumers, or replicas in other zones may still run the faulty version. Check every related workload.

**Rolling back code while keeping incompatible configuration.** Configs/flags/secrets have independent lifecycles. Verify effective revisions key by key.

**Restoring old secrets that were rotated or revoked.** Never blindly revert entire configs; retain valid, compatible credentials.

**Assuming application rollback reverses migrations.** Committed schemas and data do not auto-revert. Verify compatibility and select planned forward-fix/restore paths.

**Running down migrations immediately on rollback.** Risks losing new data or breaking still-running code. Identify rollback boundaries upfront.

**Ignoring queues and events.** Old consumers might fail on new messages or induce duplicate side effects. Check schemas, offsets, backlogs, and idempotency.

**Resetting queues/offsets to clear errors.** Risks losing work or replaying transactions. Preserve checkpoints and investigate prior to replay.

**Running technical smoke tests only.** Green health checks do not prove orders, payments, or access rights work. Check business journeys and invariants.

**Opening full traffic right after rollout.** Risks triggering latent bugs or overloading dependencies. Ramp in steps and monitor guardrails.

**Closing incidents as soon as metrics drop.** Confirm backlogs, data reconciliation, side effects, and residual risks have assigned owners.

## 15. Practical Checklist Before Closing Rollback

- [ ] Incident/change record, rollback rationale, scope, and decision owner exist.
- [ ] Rollback target looked up from release manifest with verified immutable digest.
- [ ] Provenance/signatures and registry source meet policy.
- [ ] Related replicas, workers, schedulers, consumers, and sidecars run the exact target.
- [ ] Zero traffic reaches faulty workloads or unplanned mixed versions.
- [ ] Effective config revisions, environments, secret versions, and feature flags inspected.
- [ ] Startup-only/reload-required configs actually loaded by new processes.
- [ ] Current schema is compatible with rollback artifact or approved forward-fix/recovery plan exists.
- [ ] Migration state, data invariants, baseline deltas, and reconciliation verified.
- [ ] Queues, event schemas, consumer offsets, DLQs, background jobs, and side effects reviewed.
- [ ] Replay/compensation executed solely via idempotent workflows with checkpoints.
- [ ] Health checks, smoke tests, and critical synthetic journeys pass.
- [ ] SLIs/SLOs, latency, errors, saturation, and dependencies stabilize within guardrails.
- [ ] Traffic reopened in steps where appropriate.
- [ ] Stop criteria and stop/resume authorities are defined.
- [ ] Evidence records source, timestamp, digest, config revision, schema/data state, and reviewer.
- [ ] Residual risks, findings, runbooks, and owners recorded.
- [ ] Temporary privileges revoked and post-incident review scheduled.

Rollback truly restores a service only when the right artifact runs across all relevant workloads, effective configuration is compatible, schemas and data uphold invariants, queues/side effects are handled under control, and user journeys satisfy SLOs. Verification must rest on runtime evidence and business outcomes, then be captured in incident/change records so the next on-call responder understands system state and remaining risks.
