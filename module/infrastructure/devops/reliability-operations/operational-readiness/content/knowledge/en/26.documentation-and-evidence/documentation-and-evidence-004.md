# Recording Version, Timestamp, and Environment of Evidence Creation

Evidence is meaningful only when viewers know what it describes, which system produced it, at what time, in which environment, and for which service version. A dashboard screenshot without a timestamp, a test result unlinked to a build, a configuration lacking a version, or a log omitting the region can cause teams to misread production state. During incident investigations, pre/post-release comparisons, or Operational Readiness Reviews (ORR), these gaps make evidence hard to verify and impossible to reproduce.

Managing the version, timestamp, and environment of evidence creation is the process of attaching metadata and provenance to each artifact, capturing relevant system state at collection time, protecting integrity, and maintaining links between evidence and services, releases, tests, controls, and decisions. The goal is for others to answer: when was the evidence created, by whom or what system, from which environment, using which version, covering what time window, what processing occurred, and whether it still fits the current decision.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, documentation and evidence support assessments of ownership, SLIs/SLOs, capacity, alerts, runbooks, incident response, and production handover readiness. SERVICE_NAME describes evaluating operational readiness before production; SERVICE_NAME_DESCRIBE emphasizes evidence-based ORR for safe deployment and handover decisions. Therefore, evidence must trace back to the exact service and time, remain sufficiently fresh for the evaluation target, and be protected per security and privacy requirements.

## Why Does Evidence Provenance Matter?

Provenance describes the origin and creation history of an artifact. For operational evidence, provenance separates current results from stale ones, production config from staging, observed data from simulated data, and originals from redacted copies.

Examples:

- A load test report is valid only for the tested release, dataset, and workload. Without knowing the build or environment, you cannot conclude the current release meets capacity.
- An IAM policy screenshot taken before role changes does not prove current production permissions.
- An availability dashboard lacking time window, timezone, and filters can be mistaken for system-wide health.
- A restore report omitting backup ID, recovery point, database version, and target environment cannot prove RTO/RPO.
- An incident timeline that conflates event occurrence time with recording time can distort action sequencing.
- A runbook test executed on staging does not prove on-call responders have equivalent permissions and tools in production.

Without provenance, reviewers must trust the artifact creator's word. With provenance, reviewers can inspect origin, scope, integrity, and conclusion boundaries.

### Four Core Questions

1. **What:** what is the artifact, and which control or result does it prove?
2. **When:** when did the event occur, when was the evidence created/collected, and what time range does it cover?
3. **Where:** which service, environment, account, region, cluster, or tenant did the evidence come from?
4. **Which version:** which release, source commit, image, configuration, schema, policy, test suite, and tool versions were used?

In addition, capture **who/how**: who or what system created it, who collected it, what method was used, whether any processing/redaction occurred, and who verified it. These questions form the basis for consistent metadata organization.

## Classifying Evidence and Units of Management

Not every piece of evidence is a file. It can be a log event, query result, report, dashboard snapshot, configuration export, test run, approval record, ticket, recording, manifest, or a set of linked artifacts.

| Evidence Type | Examples | Key Metadata |
|---|---|---|
| Configuration | IAM policies, alert rules, autoscaling, network rules, retention configs | Environment, resource ID, config version, export time, actor |
| Runtime observation | Metrics, logs, traces, dashboard snapshots, health checks | Event time/window, ingestion time, service/region, query/filter |
| Test result | Functional, load, failover, restore, security tests | Test suite/version, build, dataset, environment, run ID, result |
| Deployment/release | Release records, artifact digests, migrations, feature flags | Commit, build ID, image digest, deploy time, target environment |
| Operational record | Access reviews, incidents, handovers, changes, backup verifications | Record ID, owner, timestamps, status, approval and history |
| Governance | Policies, RACI, risk acceptances, ORR decisions | Document version, effective date, approver, scope |
| Supplier evidence | DPA references, support plans, audit reports, vendor cases | Vendor/product, account scope, report period, contract version |
| Recovery evidence | Backup catalogs, restore reports, failover exercises, reconciliations | Backup ID, recovery point, target environment, RTO/RPO, validation |
| Security evidence | Scan reports, audit events, penetration tests, access logs | Tool/version, scope, finding time, remediation and retest |
| Documentation | Runbooks, architecture, dependency maps, service catalogs | Document version, owner, reviewed date, applicable release |

### Evidence Items and Evidence Packages

An **evidence item** is an individual artifact with an identifier and metadata. An **evidence package** is a collection of items grouped for a single objective or assessment—such as ORR for release 2026.12.4, a restore exercise for orders-db, or incident INC-2048.

A package should include a manifest listing:

- Assessment objective and scope.
- Service, component, environment, and release.
- List of evidence items, IDs, types, and storage locations.
- Sources, timestamps, versions, and creators/collectors.
- Hashes or integrity verification mechanisms if applicable.
- Links to requirements/controls, tests, findings, and decisions.
- Redactions, access classifications, and retention.
- Limitations or missing data.

Do not merge artifacts from different sources into a single PDF while discarding original metadata. If creating a summary report, keep references to each source artifact and the package manifest.

## Designing Standard Identifiers and Metadata

Every evidence item needs a stable ID to be referenced in tickets, ORRs, audits, and incidents. Do not rely on file names or temporary URLs as sole identifiers because they can change.

### Recommended Metadata Fields

| Group | Fields | Purpose |
|---|---|---|
| Identity | evidence_id, title, type, description | Identify and understand the artifact |
| Scope | service, component, environment, account, region, tenant | Define applicable scope |
| Version | release, commit, build_id, artifact_digest, config_version, schema_version | Bind evidence to versions |
| Time | event_time, captured_at, ingested_at, period_start, period_end, timezone | Distinguish event times and observation windows |
| Provenance | source_system, source_reference, method, tool_version, query_or_filter | Explain how the artifact was generated |
| Actor | created_by, collected_by, reviewed_by, approved_by | Accountability and confirmation |
| Integrity | hash_algorithm, hash, signature_reference, immutable_record_id | Detect tampering |
| Classification | data_classification, contains_personal_data, redaction_status | Protect data |
| Lifecycle | retention_until, review_due, status, supersedes | Manage lifecycle |
| Traceability | requirement_ids, control_ids, test_run_id, incident_id, decision_id | Link to objectives and conclusions |
| Limitations | known_deviations, coverage_gaps, confidence | State evidence boundaries |

Not every artifact needs every field. Metadata profiles should depend on evidence type, but core fields like ID, scope, captured time, source, version, owner, and classification should be standardized.

### Stable Identifiers

IDs can be UUIDs or follow organizational conventions, such as EV-ORR-2026-00421. IDs must be unique within the catalog and contain no sensitive data. If an artifact is replaced, create a new item or version per policy and link `supersedes`; never silently overwrite evidence already used for approvals.

File names can be human-readable, for example:

    EV-ORR-2026-00421_orders-api_prod_access-review_2026-12-01.json

File names only assist searching. Metadata in the catalog/manifest is the official source of identity and scope.

### Metadata Must Not Become a Secret Store

Never place passwords, tokens, private keys, session cookies, secret values, full personal data, or unnecessary customer information into metadata. Use references to controlled systems. If account IDs, tenant IDs, or resource identifiers are sensitive, apply appropriate permissions and redaction.

## Managing Document and Artifact Versions

Versioning identifies which artifact was used at decision time. Distinguish the version of the document, the version of the evidence-generating system, and the version of the artifact itself.

### Three Version Layers

1. **Source/system version:** version of the software, policy, query, tool, schema, or source configuration.
2. **Artifact version:** generation or revision of the report, snapshot, export, runbook, or evidence package.
3. **Assessment/release version:** the release or ORR cycle in which the artifact supports a decision.

For instance, a load-test report can be artifact v2, produced by test suite v4.8.1, executed against an orders-api build with a specific image digest, using workload profile peak-v3, and used in the ORR for release 2026.12.4. Writing only `report-v2` is insufficient provenance.

### Versioning Operational Documentation

Runbooks, architectures, dependency maps, service ownership, and policies need:

- Document ID and version.
- Owner and reviewer.
- Created/updated timestamps and effective date if applicable.
- Applicable service/component/environment.
- Change summary or revision reference.
- Review cadence or review triggers.
- Links to prior versions and approval records.
- Status: draft, approved, deprecated, or superseded.

When a runbook changes, retain version history so investigators know which instructions were in force during an incident. If an old version is no longer safe, mark it deprecated and redirect clearly; do not leave two "latest" versions coexisting.

### Versioning Test Results

Test results must bind to:

- Test code/suite version and test configuration.
- Application build, source commit, and artifact digest.
- Dataset ID/version/seed and data profile.
- Workload profile, parameters, and generator version.
- Environment manifest and dependency mode.
- Tool version, runner/agent version, and relevant flags.
- Run ID, timestamps, duration, and outcome.
- Retry/rerun history if any.

When re-running tests after a bug fix, create a new run and link it to the previous run. Do not overwrite failed results with passing ones; both are needed as history to understand changes.

### Versioning Configurations

Production configuration changes over time. Configuration evidence must specify version or snapshot ID, resource scope, export timestamp, and source. For Infrastructure as Code, link commit/tag and deployment records. For console or API changes, store audit events/config exports showing who changed what and when.

Do not record only a Git commit if runtime config can drift from the repository. Runtime or cloud control-plane state evidence is required to prove the config was applied.

## Managing Time and Timestamps

Time is critical in SLIs/SLOs, incidents, releases, backups, restores, access reviews, and audits. A timestamp lacking a timezone or unclear on whether it marks event occurrence or collection time can lead to wrong conclusions.

### Distinguishing Time Fields

| Time Field | Meaning | Example |
|---|---|---|
| event_time / occurred_at | When the actual event happened or the source recorded it | Alert fired at 10:14 UTC |
| captured_at | When the artifact/snapshot was created or data exported | Dashboard snapshot at 10:20 UTC |
| ingested_at | When the evidence platform received the artifact | File uploaded at 10:23 UTC |
| period_start / period_end | Time window aggregated by the metric/report | SLI window 09:00–10:00 UTC |
| effective_at | When the policy/config/version took effect | Policy version 3 effective Dec 01 |
| reviewed_at | When the reviewer inspected the evidence | Review at 11:00 UTC |
| approved_at | When the authorized person approved | ORR decision at 12:15 UTC |
| expires_at / retention_until | When access, evidence, or approval expires | JIT access expires at 13:00 UTC |

Do not collapse every meaning into one generic timestamp field. If a source provides only one timestamp, record the source field name and explain what point in time it represents.

### Standardizing Timezones

Store machine timestamps in ISO 8601 UTC, such as `2026-12-01T10:14:32Z`. If the source uses local time, retain the original timezone or offset in metadata and normalize a UTC field for sorting and comparison.

Example:

- `2026-12-01T17:14:32+07:00`
- `2026-12-01T10:14:32Z`

Both represent the exact same instant. Writing only `17:14` or `UTC+7` without a date and context is insufficient for audits.

For recurring schedules or future times, use named timezones like `Asia/Ho_Chi_Minh` rather than fixed offsets if schedules must handle daylight saving in other regions. UTC suits event timestamps; local timezones remain useful for operators reading shift schedules and contractual deadlines.

### Clock Synchronization and Clock Drift

Hosts, containers, databases, CI runners, and logging platforms must synchronize clocks via NTP or platform-standard mechanisms. Large clock drift can corrupt event ordering across systems.

When collecting evidence, record:

- System time source if needed for investigation.
- Known skew or synchronization status.
- Original timestamp and normalized timestamp.
- Correlation IDs, trace IDs, or sequence numbers to assist causal ordering.
- Handling for late-arriving events or asynchronous ingestion.

Never manually alter raw timestamps to make a timeline look continuous. When normalizing, preserve the original field and document the transformation. For incident timelines, distinguish `occurred_at` from `recorded_at`; for telemetry, distinguish event time from ingestion time.

### Observation Windows Must Be Explicit

Aggregated metrics or reports must specify period start/end, timezone, resolution/step, filters, aggregation, and missing-data treatment. A dashboard showing 99.9% availability without window and query definitions is insufficient to verify an SLO.

Explicitly document:

- Evaluation window (e.g., 30 days or 7 days).
- Service, endpoint, region, tenant, or cohort.
- SLI query or metric definition/version.
- Exclusions/maintenance windows if any.
- Sampling, aggregation, and resolution.
- Whether missing/late telemetry counts as errors or is excluded from samples.
- Snapshot creation timestamp.

## Tying Evidence to Its Originating Environment

Evidence must distinguish production, preproduction, staging, development, sandbox, test tenants, and recovery environments. A label like `prod-like` is insufficient without describing specific characteristics.

### Environment Identity

Each artifact needs environment identification via one or more fields:

- Environment ID and environment type.
- Organization/account/project/subscription.
- Region, zone, cluster, namespace, or resource group.
- Service/component and version.
- Tenant/cohort if relevant.
- Network boundary or deployment target.
- Dependency mode: production, sandbox, mock, or simulator.
- Data classification and dataset reference.

Do not rely solely on hostnames or free-form labels that can collide across environments. Prefer IDs from the service catalog, cloud account, cluster, or deployment system.

### Environment Manifest

An environment manifest describes environment state at test/collection time. It lets readers see under what conditions a report was produced.

Common fields include:

- Environment ID, owner, purpose, and capture timestamp.
- Release/build/image digest.
- Runtime, OS/base image, database/broker versions.
- Topology, node count, region/zone, and capacity.
- Network, DNS, TLS, and identity policies.
- Config version or snapshot reference.
- Dataset ID/version and data classification.
- Dependency mode and vendor sandbox/contract versions.
- Quotas, rate limits, and scaling policies.
- Observability, alert rule, and runbook versions.
- Deviations from production.

Never put secret values into manifests. Use secret manager references/versions and record only details sufficient to identify the configuration used.

### Documenting Differences from Production

A test environment may be smaller, use sandboxes, or lack a failure domain. Document deviations with:

- Differing components and attributes.
- Known production values vs. test values.
- Reason for the difference.
- Affected verification goals.
- Whether results may be optimistic or pessimistic compared to production.
- Supplemental tests or compensating measures.
- Owner, review date, and conclusion boundaries.

If testing on a single zone, do not claim multi-zone failover is proven. If using a vendor sandbox, do not claim production quotas or latencies are proven. If the database is much smaller, document limits on capacity and restore duration conclusions.

## Recording Software Versions and Build Supply Chain

Release evidence must trace from source to artifact and deployment target. A user-entered version string alone may not verify the actual running artifact.

### Release/Build Information

- Repository and source commit (immutable commit hash).
- Branch/tag or release reference.
- Build pipeline/run ID and timestamp.
- Build toolchain/runtime versions.
- Dependency lockfile or SBOM reference if available.
- Artifact name, version, and cryptographic digest.
- Container image digest, not just mutable image tags.
- Signing/attestation reference if used by the organization.
- Deployment record, target environment, and rollout time.
- Feature flag/config version.
- Migration/schema version.
- Rollback artifact/version and compatibility constraints.

### Commits, Tags, and Artifact Digests

Commit hashes identify the source tree; tags/release names aid human readability; artifact digests pinpoint the exact binary/image executed. Tags like `latest` or `stable` can move to different artifacts over time, so evidence should record immutable digests.

If builds are not reproducible, provenance still needs to specify pipeline, inputs, toolchain, and produced artifact. Do not claim a rebuilt binary is bit-for-bit identical without a reproducible build process and corresponding evidence.

### Build Provenance and Attestation

Build provenance can record:

- Source repository/commit.
- Builder identity and pipeline.
- Build invocation/parameters.
- Dependencies and base images.
- Artifact digest.
- Signing identity and attestation reference.
- Build timestamp and policy check results.

Attestations or signatures verify origin and integrity under an established trust model. A valid signature does not by itself prove code is secure or thoroughly tested; check signer trust, scope, and policy.

## Linking Evidence to Releases, Controls, and Decisions

Evidence should have bidirectional traceability. From a requirement/control you can locate supporting evidence; from an evidence item you can see which release, ORR, incident, or decision relied on it.

Reference linkage chain:

    Requirement -> Control objective -> Implementation -> Test/Observation -> Evidence item -> Review finding -> Decision

For example, a control objective requires production access to be restricted and periodically reviewed. The evidence package might hold an IAM export at capture time, access review records, JIT grant/revoke samples, and audit events. Each item must indicate account/environment, timestamp, policy/config version, and reviewer.

### Traceability Matrix

| Object | IDs/Versions to Link | Required Evidence |
|---|---|---|
| Requirement | Requirement ID, source/version | Applicability decision and source reference |
| Control | Control ID, implementation/config version | Config export, tests, and operational records |
| Service | Service ID, owner, component | Service catalog and dependency scope |
| Release | Release ID, commit, build, digest | Pipeline, deployment, and validation |
| Environment | Environment ID, manifest version | Topology/config snapshot and deviations |
| Test | Test suite/version, run ID | Results, parameters, dataset, and logs |
| Incident | Incident ID, timeline version | Events, actions, decisions, and recovery evidence |
| Finding | Finding ID, severity, owner | Remediation, retest, and closure evidence |
| Decision | Decision ID, approver, timestamp | Rationale, evidence references, and conditions |

Do not populate links just to fill a URL field. References must open for authorized users, remain stable over retention, and point to the exact version used.

## Integrity, Authenticity, and Change History

Evidence must be protected against accidental modification or tampering. Depending on artifact type and criticality, use hashes, digital signatures, immutable storage, audit logs, or approval workflows.

### Hashes and Checksums

Cryptographic hashes like SHA-256 detect whether a file changed after hashing. Record algorithm and digest alongside the artifact ID. When downloading/moving files, recompute and compare hashes.

Hashes do not prove who created the file or that content is accurate. If an attacker can alter both the file and the hash manifest, hash checks alone fail. Protect manifests, use signatures/attestations, or store hashes in a system with auditing and separated permissions.

### Signatures and Approvals

For critical evidence, require the creator or system to sign artifacts/manifests. Approval records must capture approver identity, role, timestamp, decision, scope, and approved version. If an artifact changes after approval, re-evaluate approval status.

Do not use an image of a signature or typed name inside a document as sole proof of approval. Prefer workflows with audit trails, authenticated identities, and links to exact artifact versions.

### Immutable/WORM Storage

Immutable or WORM storage reduces the ability to modify/delete within the retention period. Configure retention, legal holds, admin permissions, replication, and break-glass procedures. Immutable storage does not fix an artifact that was wrong at creation; review source and content.

### Audit Trail

Log actions such as:

- Create, upload, download, export, and view if needed.
- Edit metadata, change version, redact, or supersede.
- Share, modify permissions, revoke access.
- Approve, reject, revoke approval.
- Retention hold, archive, delete, or legal hold.
- Recompute hashes, verify signatures, and integrity checks.

Audit trails need actor, action, timestamp, target ID, outcome, and access origin. Restrict administrative rights so no single person can silently swap an artifact and erase their own tracks.

## Chain of Custody and Collection Workflow

Chain of custody tracks who created, collected, transferred, processed, stored, and accessed evidence. It is especially critical for incident/security evidence, audits, disputes, and data requiring proof of non-tampering.

### Reference Collection Workflow

1. Define objective, scope, and evidence ID.
2. Assign collector and reviewer.
3. Record source, resource/environment, and timestamp.
4. Collect using approved methods/tools.
5. Preserve the original if needed and create a separate working copy.
6. Compute hash/signature per policy.
7. Log every transform, normalization, redaction, or conversion.
8. Upload to the repository with proper classification and access group.
9. Verify the uploaded file via hash or integrity check.
10. Update the manifest and link to control/test/incident.
11. Review completeness, scope, and freshness.
12. Store audit records and retention metadata.

### Originals and Derived Copies

When redacting or converting formats, keep references to the original per policy and create a derived artifact with its own ID. Record:

- `derived_from` or source evidence ID.
- Performing person/tool.
- Timestamp and tool version.
- Removed or transformed fields/sections.
- Reason and approval if required.
- Hashes of both original and derived copies.

Never edit the original to mask sensitive data and still call it raw evidence. Do not strip source metadata when converting CSV to PDF or screenshots into reports.

### Automatically Generated Evidence

CI/CD, monitoring, cloud audits, and test platforms can generate evidence automatically. Specify service identity, pipeline/job ID, tool version, timestamp source, output location, and integrity controls. Automation does not eliminate review: pipelines can run against the wrong environment, use bad data, or upload incomplete artifacts.

## Freshness, Validity, and Review Cadence

Evidence may be accurate when created yet fail to represent current state. Freshness depends on control type, rate of change, risk, and decision objective.

### Factors Affecting Freshness

- Release and configuration change frequency.
- Volatility of access, vendors, dependencies, and topology.
- SLO reporting windows and telemetry delays.
- Cadences for backup/restore, access reviews, or vulnerability scans.
- Validity periods of contracts, certifications, or policies.
- Incidents, findings, or risk changes.
- Sensitivity and impact if evidence is stale.

Do not enforce one universal maximum age across all evidence. An access review may follow a policy-defined schedule; a deployment snapshot may pertain to a single release; a vendor audit report covers a specific audit period; an SLI dashboard requires an explicit window and telemetry freshness.

### Evidence Statuses

Statuses can be managed as:

- CURRENT: still fits the assessment scope and timing.
- STALE: past review window or changes require recollection.
- SUPERSEDED: replaced by a newer version.
- EXPIRED: passed its defined validity deadline.
- REVOKED: withdrawn due to bad source, wrong scope, or integrity issue.
- UNDER_REVIEW: suitability currently being verified.
- ARCHIVED: retained for historical reference, not current evidence.

Status rules must follow policy and evidence type. CURRENT does not mean a control passes; it only indicates the artifact remains eligible for evaluation. Reviewers must still inspect content and results.

### Recollection Triggers

Recollect or re-review when:

- Releases, rollbacks, hotfixes, or migrations occur.
- Config, IAM, network, secrets, alerts, or SLOs change.
- Service moves region, account, cluster, or vendor.
- Test datasets/workloads/environments change.
- Incidents or audit findings reveal earlier evidence was inaccurate.
- Runbooks/architecture/dependency maps are updated.
- Contracts, support plans, policies, or certifications change.
- Evidence fails hash, signature, or access checks.
- Review window expires.

Old evidence retains historical value. Do not delete it simply because a new version exists; mark it superseded and link to the replacement version.

## Protecting Data and Access in the Evidence Repository

Evidence may hold sensitive production details: logs, traces, account IDs, IPs, topology, vulnerabilities, access records, customer data, incident discussions, or vendor diagnostics. The repository must enforce classification, least privilege, and retention.

### Classification and Access Control

Define who needs to:

- Create or upload evidence.
- View evidence during ORR.
- Review/approve.
- Export or share externally.
- Administer retention and legal holds.
- Delete or supersede artifacts.

Separate contributor, reviewer, approver, and repository administrator permissions where risk demands. Enforce SSO/MFA, auditing, and access reviews. Do not grant broad access across all of engineering if only one team needs incident/security artifacts.

### Redaction and Minimization

- Remove secrets, credentials, session tokens, and private keys.
- Mask personal identifiers when identification is unnecessary.
- Bound logs/traces to needed time ranges and fields.
- Avoid capturing customer payloads in screenshots.
- Use controlled links instead of duplicating files across channels.
- Document redaction and keep originals in restricted storage if needed.

### Retention and Deletion

Retention must reflect policy, contracts, legal obligations, and audit goals. Record retention start time, expiration date, legal holds, and owner. On deletion, log audit events and verify replicas/copies per platform capabilities.

Do not retain every piece of evidence indefinitely "just in case of an audit." Keeping data too long increases exposure risk and cost. Conversely, deleting too early breaks investigations or compliance obligations. Authorized roles must define retention per type.

## Storage, Organization, and Traceability

The evidence repository must help assessors locate items by service, release, environment, control, incident, time, and owner. Folder structures help, but do not replace a metadata catalog.

### Reference Organization Structure

    evidence/
      services/
        orders-api/
          releases/
            2026.12.4/
              orr/
                manifest.yaml
                environment/
                tests/
                configuration/
                operations/
                decisions/
          incidents/
            INC-2048/
              manifest.yaml
              timeline/
              diagnostics/
              recovery/
          recurring-controls/
            access-review/
            backup-restore/
            vulnerability/

This is an example logical layout. Organizations may use GRC tools, object storage, document management, or incident platforms. Appropriate access controls, versioning, backups, search, and retention are required.

### Search and Indexing

Index metadata by:

- Service/component and owner.
- Environment/account/region.
- Release/build/commit/digest.
- Evidence type and control ID.
- Incident/test/run ID.
- Event/capture time and period.
- Status/freshness.
- Classification and access group.

Do not index sensitive content into a broadly accessible search service. Index references or redacted fields. Check that links will not expire before ORR and remain valid across required retention.

### Avoiding Duplicates and Unsourced Copies

An artifact may be uploaded multiple times or renamed. Use evidence IDs and hashes to detect duplicates; record source and canonical reference. If copies exist for sharing, record `copy_of` and copy permissions. Prevent assessors from picking an old report by mistake due to similar file names.

## Linking Evidence to Changes and Effective Times

When releases or configurations change, evidence must show whether it applies before or after the change. This matters especially for approvals, access reviews, alert tests, and security controls.

### Release Evidence Timeline

A release package may record:

- Selected source commit.
- Build start/end and artifact digest.
- Test runs and environment manifest.
- Approvals and change records.
- Deployment start/end, target environment, and rollout stages.
- Config/feature flag snapshots before and after.
- Smoke/health/SLO validation.
- Rollback or post-deploy observations.

Every timestamp must include timezone and references. Do not use release-note creation time as deployment time if the two events differ.

### Configuration Snapshots

Before and after changes, capture snapshots or exports of key configs. Record:

- Resource ID and scope.
- Config version or API revision.
- Captured time and effective time if different.
- Actor/change ID.
- Source of truth and drift status.
- Redacted sensitive fields.
- Hash/immutable reference if applicable.

Snapshots do not prove config took effect across every instance. If the control plane applies changes asynchronously, collect runtime evidence or rollout status to confirm.

## Sample Evidence Manifest

The YAML below illustrates an evidence item used in an ORR. This is not a mandatory schema for a specific tool; organizations can map it into their evidence catalog or GRC system.

    evidence:
      id: EV-ORR-2026-00421
      title: orders-api production access review
      type: access-review
      description: Review record and supporting IAM evidence for the release assessment
      scope:
        service: orders-api
        component: production-iam
        environment: production
        account_reference: approved-account-reference
        region: region-a
      version:
        assessment: ORR-2026.12.4
        release: 2026.12.4
        commit: immutable-commit-reference
        config_version: iam-policy-revision
      time:
        event_time: 2026-12-01T09:00:00Z
        captured_at: 2026-12-01T10:15:00Z
        ingested_at: 2026-12-01T10:20:00Z
        period_start: 2026-11-01T00:00:00Z
        period_end: 2026-12-01T00:00:00Z
        timezone: UTC
      provenance:
        source_system: approved-iam-platform
        source_reference: restricted-export-reference
        method: signed-export
        tool_version: exporter-version
      actors:
        created_by: iam-platform
        collected_by: security-reviewer
        reviewed_by: service-owner
        approved_by: security-owner
      integrity:
        hash_algorithm: SHA-256
        hash: digest-reference
        signature_reference: signed-manifest-reference
      classification:
        level: internal-restricted
        contains_personal_data: false
        redaction_status: applied
      traceability:
        requirement_ids:
          - REQ-ACCESS-01
        control_ids:
          - CTRL-IAM-02
        release_id: REL-2026.12.4
        decision_id: ORR-DEC-017
      lifecycle:
        status: current
        retention_until: 2027-12-01
        review_due: 2027-03-01

Identifiers and timestamps in the sample are illustrative. Never copy fake account references, digests, or approvals into real records. `event_time`, `captured_at`, and `ingested_at` must reflect actual source meanings; do not fill them with identical values when timestamps differ.

## Sample Environment Manifest and Release Provenance

An evidence package often needs to bind items to a specific environment and release.

    environment:
      id: production-region-a
      type: production
      captured_at: 2026-12-01T10:15:00Z
      owner: commerce-platform
      scope:
        account: approved-account-reference
        region: region-a
        cluster: cluster-reference
      software:
        service: orders-api
        release: 2026.12.4
        commit: immutable-commit-reference
        image_digest: sha256:digest-placeholder
        runtime: approved-runtime-version
        schema: orders-schema-v18
      configuration:
        snapshot_id: config-snapshot-reference
        source_commit: config-repository-commit
        effective_at: 2026-12-01T09:45:00Z
      dependencies:
        database_version: managed-db-version
        broker_version: broker-version
        identity_mode: workload-identity
      observability:
        alert_rules_version: alert-config-v12
        slo_definition_version: slo-v5
      deviations: []

    release_provenance:
      release_id: REL-2026.12.4
      source:
        repository: approved-repository-reference
        commit: immutable-commit-reference
        tag: release-tag
      build:
        pipeline_id: build-run-reference
        builder: trusted-builder-identity
        started_at: 2026-12-01T08:00:00Z
        completed_at: 2026-12-01T08:12:00Z
        toolchain: build-toolchain-version
      artifact:
        name: orders-api
        version: 2026.12.4
        digest: sha256:digest-placeholder
        signature: signature-reference
      deployment:
        change_id: CHG-2026-0412
        environment: production-region-a
        started_at: 2026-12-01T09:40:00Z
        completed_at: 2026-12-01T09:48:00Z
        deployed_digest: sha256:digest-placeholder

Actual manifests should pull values from automated or verified sources, avoiding manual version entry that could be wrong. If a dependency is not captured, record `unknown` or note a gap rather than guessing a version.

## Example: Proving a Release Has Been Verified

Suppose a team prepares an `orders-api` release and needs ORR confirmation of production access, performance, alerting, and rollback. Four PDF reports alone are insufficient if no one knows which build and environment they came from.

### Packaging by Release

The team creates assessment ID `ORR-2026.12.4`, linking service ID, release ID, and change record. The build pipeline supplies commit, toolchain, build ID, image digest, and signing reference. The deployment system supplies environment, region, rollout time, and actual deployed digest.

### Binding Test Results to Environments

The load test report links test suite version, dataset profile, workload profile, environment manifest, and run ID. The alert exercise records alert rule version, receiver route, timestamps, and acknowledgement. The rollback exercise records current release, target version, config/schema compatibility, and smoke test results.

### Collecting and Reviewing Evidence

The evidence collector assigns an ID to each item, recording capture time, source, actor, classification, and hash. Reviewers check scope, freshness, and links. If a dashboard snapshot was taken before a config change, it is marked as applying only to pre-change state; the team recollects after rollout.

### Making a Scoped Decision

ORR can conclude that performance tests passed on the described topology, alert routing was tested, and rollback succeeded with the current schema. If the payment sandbox differs from production, explicitly note that real provider latency/availability is unproven and add canary guardrails to the release plan. The decision record links evidence IDs and approvers.

When the next release changes the image digest, schema, or alert config, the old package retains historical value but does not automatically prove the new release. Fresh evidence is needed for affected controls.

## Integrating into Operational Readiness Review

ORR must verify that evidence traces back to the right service, release, environment, and timestamp. Assessors should check:

1. Does each evidence item have an ID, type, description, and owner?
2. Are source system, source reference, and collection method clear?
3. Are event time, capture time, ingestion time, and period distinguished?
4. Do timestamps include timezone/UTC and come from reliable clocks?
5. Are release, commit, build, artifact digest, and config/schema versions attached where relevant?
6. Does environment identity include account, region, cluster, tenant, and dependency mode?
7. Are environment manifests and deviations from production stored?
8. Is there bidirectional linkage among requirements, controls, tests, evidence, findings, and decisions?
9. Are hashes/signatures/audit trails commensurate with criticality?
10. Do originals, redacted copies, and derived artifacts have separate provenance?
11. Is evidence still current and within its review window?
12. Are classification, access, retention, and deletion defined?
13. Are links accessible and package manifests complete?
14. Does automated evidence carry source identity, pipeline/tool versions, and validation?
15. Are limitations or unknowns explicitly stated in the ORR decision?

Evidence may include the evidence catalog, manifests, environment snapshots, release provenance, test run reports, config exports, source audit events, hash/signature verifications, approval records, retention policies, and ORR decision logs. Evidence must bind to the exact assessed version and timestamp.

If a report omits build or environment when those factors affect outcomes, it cannot prove current release state. If timestamps lack timezones or observation windows, they cannot be reliably correlated with incident/release timelines. If an artifact was modified without history, recollect or re-verify integrity before use.

## Checklist for Recording Version, Timestamp, and Environment

- [ ] Each evidence item has a stable ID, type, description, and owner.
- [ ] Service, component, environment, account, region, and tenant scopes are recorded when relevant.
- [ ] Source system, source reference, collection method, and tool version are traceable.
- [ ] Event time, captured time, ingested time, and period start/end are distinguished.
- [ ] Timestamps use ISO 8601/UTC or include explicit timezone/offset.
- [ ] Clock synchronization and time skew are considered when needed.
- [ ] Release, commit, build ID, artifact digest, schema, and config versions are attached.
- [ ] Environment manifest records topology, sizing, dependencies, policies, and data profile.
- [ ] Deviations from production list impact, owner, and conclusion boundaries.
- [ ] Test results include test suite/version, run ID, parameters, and dataset/workload references.
- [ ] Evidence package has a manifest linking requirements/controls/tests/decisions.
- [ ] Hashes/signatures/immutable storage are applied according to risk level.
- [ ] Originals and derived/redacted copies have separate IDs, histories, and source references.
- [ ] Audit trails log create, update, access, share, approve, and delete where required.
- [ ] Freshness/status and recollection triggers are defined.
- [ ] Classification, access control, retention, legal holds, and deletion have owners.
- [ ] Links and evidence references are checked for accessibility before ORR.
- [ ] Unknowns, missing metadata, and evidence limitations are documented clearly.
- [ ] Decision records reference the exact reviewed artifact versions.

Non-applicable items require justification. Passing items need corresponding manifests, source records, or integrity checks. Do not mark pass solely because a file sits in a folder; verify right scope, right version, right timestamp, and intact content.

## Common Mistakes

- **Storing files without metadata:** readers cannot tell origin or scope. Create evidence IDs and manifests.
- **Using file names as the sole version:** files can be renamed or overwritten. Track versions in a catalog and keep history.
- **Recording a single generic timestamp:** conflates event time with capture/ingestion time. Separate time fields.
- **Omitting timezones:** cross-system timelines drift. Normalize to UTC while keeping source timezone.
- **Unsynchronized clocks:** events appear out of order. Use NTP and note clock drift where present.
- **Unlinking reports from builds/digests:** test results cannot identify the artifact. Record commit, build, and immutable digest.
- **Treating tags as digests:** tags can move to different images. Store actual deployed digests.
- **Recording Git commits while ignoring runtime config:** production config can drift. Capture snapshots from applied state.
- **Labeling staging as prod-like without description:** hides differences in topology, quotas, and dependencies. Use environment manifests and deviation registers.
- **Overwriting old reports:** loses result and decision history. Create new versions/runs and link `supersedes`.
- **Hashing without protecting the manifest:** attackers can alter both file and digest. Use signatures, access separation, and auditing.
- **Assuming hashes prove provenance:** hashes only check post-creation integrity. Source identity and chain of custody are still required.
- **Redacting directly on originals:** makes it impossible to tell how data was transformed. Keep controlled originals and create derived copies.
- **Reusing stale evidence for new releases:** configs or dependencies may have changed. Evaluate freshness by triggers.
- **Using expiring links or personal accounts:** reviewers cannot verify. Use shared repositories with proper access and retention.
- **Omitting data classification:** causes overly broad sharing or excessive retention. Assign classification and access groups.
- **Keeping all evidence forever:** increases risk and cost. Apply retention and legal holds per source.
- **Unlinking evidence from decisions:** unclear which artifacts approvers relied on. Record evidence IDs and exact versions in decision records.
- **Blindly trusting automation:** pipelines may pull from the wrong environment or use wrong queries. Verify source, parameters, and output.

Managing the version, timestamp, and environment of evidence ensures every readiness conclusion can be evaluated in proper context. When artifacts carry identifiers, provenance, clear timestamps, release/environment manifests, integrity protection, freshness, and links to controls/decisions, operations teams can explain exactly which state the evidence reflects and where its boundaries lie. This underpins traceable, verifiable, and accountable deployment and production handover decisions in ORR.
