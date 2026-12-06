# Maintaining Data Export Paths and Platform Exit Plans When Needed

> **Chapter:** Adoption and Rollout  
> **Module context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product that enables developers to self-create services, provision resources, and deploy via golden paths. An IDP combines a service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience measurement.  
> **Focus:** Designing verifiable data export paths and controlled platform exit plans; ensuring the organization retains access to data, metadata, configurations, artifacts, operational history, and the ability to migrate workloads to alternative environments when required.  
> **Convention:** System names, formats, timeframes, RPO/RTO figures, and metrics in this lesson are illustrative examples. Replace them with your organization's service contracts, data classifications, legal requirements, and actual operational capabilities.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish data export, backup/restore, portability, migration, and platform exit.
2. Explain why an IDP must maintain export paths even with no immediate exit plan.
3. Inventory data, metadata, configurations, artifacts, state, logs, metrics, and audit records.
4. Classify data by ownership, sensitivity, retention, residency, and criticality.
5. Design export contracts with schemas, versioning, pagination, snapshots, checksums, and access controls.
6. Choose open formats and APIs usable independently of the platform implementation.
7. Build scheduled and incremental export paths with completeness verification.
8. Handle secrets, encryption keys, credentials, and infrastructure state safely.
9. Identify proprietary dependencies and lock-in across templates, APIs, workflows, and provider services.
10. Build mappings from platform resources to target environments.
11. Draft exit plans covering triggers, scope, owners, timelines, costs, and acceptance criteria.
12. Design migration runbooks, data validation, reconciliation, and cutovers.
13. Build rollback/fallback paths when migrations fail or targets are unready.
14. Govern retention, deletion, audits, legal holds, and provider contracts at service termination.
15. Rehearse exports/restores/exits and measure execution readiness.
16. Apply the framework to a case study migrating a workload group off an IDP.
17. Build checklists proving the organization can retrieve data and sustain operations.

## 1. Why Maintain Data Export Paths?

An Internal Developer Platform often becomes the central coordinator of the software lifecycle: the catalog stores ownership and dependencies; provisioning workflows create resources; templates generate source code; deployment systems hold release metadata; policy engines log decisions; observability stores telemetry; support tools hold incidents and resolution history.

If all of this information is accessible only through a proprietary portal or database, the organization risks losing operational continuity when:
- Switching vendors or underlying platform technologies.
- Merging two platforms or spinning out a domain.
- Terminating a provider contract.
- Facing steep vendor price hikes or end-of-support notices.
- Current architecture fails data residency or regulatory mandates.
- The platform control plane suffers a prolonged outage.
- Independent recovery from backups is required.
- Workloads move elsewhere after acquisitions, divestitures, or organizational restructuring.

### 1.1. Export Is an Operational Capability, Not an End-of-Contract Chore

Waiting until provider departure to design exports often uncovers painful surprises:
- APIs cannot extract complete records.
- Critical metadata lives only inside the UI.
- Resource IDs lack cross-system mappings.
- Logs have already expired past retention.
- Secrets cannot be exported or reissued easily.
- Workflows depend on proprietary runtimes.
- Data schemas lack documentation.
- Export volumes hit crippling API rate limits.
- Nobody knows the dependency order to rebuild services.

Export paths must be engineered, maintained, and tested across the entire platform lifecycle.

### 1.2. Exit Readiness Creates Optionality

An exit plan may never be triggered. Yet preserving exit capability still helps:
- Strengthen contract negotiations.
- Reduce single-provider dependency.
- Enforce data lifecycle governance.
- Accelerate incident recovery.
- Support audits and legal discovery.
- Migrate workloads domain by domain.
- Preserve future architectural flexibility.

### 1.3. Not Everything Transfers As-Is

Some assets export directly—such as source code, metadata, database snapshots, or OCI images. Others must be reconstructed or converted:
- Provider-managed identities.
- Cloud-specific IAM roles.
- Managed service configurations.
- Proprietary workflow definitions.
- Policy engine syntax.
- Runtime-specific resource objects.
- Encryption keys and HSM-backed material.

Exit plans must separate portable, convertible, reconstructable, and non-transferable assets.

## 2. Distinguishing Export, Backup, Portability, Migration, and Exit

| Concept | Purpose | Key question |
| --- | --- | --- |
| Export | Extract data/assets out of a system via format/API | What can we retrieve? |
| Backup | Copy state for recovery from loss/incidents | What state can we restore to? |
| Restore | Bring backups back into a usable environment | Do data and services function afterward? |
| Portability | Ability to reuse/move data and workloads across environments | Are we tied to proprietary formats/runtimes? |
| Migration | Move data, configs, workloads, and ops to a target | How do we move while keeping integrity? |
| Platform exit | End or reduce platform/provider reliance in a controlled way | Who decides, executes, accepts, and closes service? |

### 2.1. Exports Do Not Replace Backups

Exports produce JSON/CSV files for analysis or migration without necessarily guaranteeing transactional consistency, point-in-time recovery, or database engine state.

Backups serve recovery objectives; exports serve portability, access, and usability. Systems typically need both paths independently.

### 2.2. Backups Do Not Prove Portability

A managed database backup may restore solely into the same vendor or engine version. Prove portability by restoring or importing into an independent target or supported neutral format.

### 2.3. Migration Does Not Equal Complete Exit

Data may copy cleanly while:
- DNS still points at the old platform.
- CI/CD still deploys through the old platform.
- Secrets still pull from the old provider.
- Incident contacts still route to the old team.
- Audit records remain unmigrated.
- Contracts remain active.
- Data has not been deleted per policy.

Exit finishes only once services, people, data, controls, contracts, and operations have fully transitioned or closed cleanly.

## 3. Data Portability Design Principles

### 3.1. Consumer-Owned Data

Identify data owned by:
- Application/service owners.
- Platform product/capability owners.
- Infrastructure/provider owners.
- Security/data governance.
- Organization-wide operations.

Consumers must be able to access and retrieve data under their stewardship per policy.

### 3.2. Open Formats and Documented Contracts

Favor standard, schema-backed formats:
- JSON/YAML for metadata and configuration.
- CSV/Parquet for tabular/analytics exports.
- SQL dumps or logical replication for relational data.
- OCI image format for container artifacts.
- Git repositories/archives for source and declarative configs.
- OpenTelemetry-compatible formats or documented telemetry exports.
- OpenAPI/AsyncAPI/JSON Schema for interface contracts.

Open formats alone do not guarantee semantic portability. Document field meanings, identifiers, relationships, and version compatibility.

### 3.3. Complete Enough for the Use Case

Export contracts must specify:
- Included/excluded data.
- Time range.
- Snapshot consistency.
- Pagination/partitioning.
- Deleted/tombstoned records.
- Schema version.
- Redaction rules.
- Retention.
- Encryption.
- Maximum export size.
- Expected completion time.

### 3.4. Secure by Default

- Encrypt in transit and at rest.
- Assign least-privilege export roles.
- Audit every export request.
- Enforce separate approvals for sensitive data.
- Omit secrets from generic metadata bundles.
- Issue time-limited download links.
- Verify destinations and recipients.
- Record checksums and manifests.

### 3.5. Repeatable and Testable

Exports require:
- Automation.
- Idempotent execution.
- Stable naming.
- Manifests and checksums.
- Retry/resume support.
- Failure reporting.
- Restore/import testing.
- Named owners and support routes.

## 4. Scoping Data and Assets to Export

An exit inventory extends far beyond business databases.

| Asset category | Contents | Example export |
| --- | --- | --- |
| Service catalog | Services, owners, tiers, dependencies, lifecycles | JSON/CSV |
| Resource inventory | Resource IDs, regions, tags, statuses | JSON |
| Application source | Source repositories, branches, tags | Git mirrors/archives |
| Platform templates | Template sources, versions, metadata | Git archives/packages |
| Infrastructure as code | Terraform, Pulumi, manifests | Source bundles |
| Infrastructure state | Resource mappings, state snapshots | Encrypted state exports |
| Database data | Schemas, tables, sequences, large objects | SQL/logical exports |
| Object data | Files, objects, metadata | Object exports/manifests |
| Event data | Topics, schemas, retention/configs | Schemas + event archives where required |
| Secrets metadata | Secret references, owners, rotation metadata | Metadata only |
| Identity/policy | Roles, groups, bindings, policy rules | Declarative exports |
| CI/CD | Pipeline definitions, variable metadata, artifacts | YAML/API/archives |
| Container artifacts | Images, signatures, SBOMs | OCI registry copies |
| Observability | Dashboards, alerts, SLOs, telemetry | JSON/OpenTelemetry |
| Audit records | Access logs, changes, policy decisions | Immutable exports |
| Incidents/support | Incident histories, runbooks, knowledge | Structured exports |
| Documentation | Guides, ADRs, migration records | Markdown/source archives |
| Contracts | Provider agreements, support terms, licenses | Approved records |

### 4.1. Metadata Matters as Much as Payload

A raw database dump alone fails to capture:
- Which service owns the database.
- Which environment/region it serves.
- Data classification.
- Retention mandates.
- Dependencies.
- Consumer applications.
- Restore priority.
- Encryption key references.

Export metadata alongside payloads so target environments can understand and operate resources.

### 4.2. Avoid One Blanket Export Policy

Data varies in sensitivity, retention, and legal basis. One bundle may contain internal-general metadata, while database payloads or audit logs demand strict approvals and restricted destinations.

### 4.3. Define Exclusions Explicitly

Document excluded items:
- Provider internal telemetry outside customer contracts.
- Plaintext secrets.
- Personal data beyond authorized purposes.
- Reconstructable ephemeral caches.
- Expired temporary build artifacts.
- Proprietary provider internals lacking export interfaces.

Every exclusion requires a rationale, owner, and impact assessment—never leave consumers guessing what gets left behind.

## 5. Data Classification, Ownership, and Retention

### 5.1. Classification

| Class | Examples | Export controls |
| --- | --- | --- |
| Public/internal general | Approved docs, template examples | Standard access |
| Internal operational | Catalog, deployment metadata, resource inventories | Authenticated role |
| Confidential | Business data, incident details, internal topology | Restricted approval/encryption |
| Sensitive regulated | Personal data, payment/health/regulated records | Legal/data authority, residency controls |
| Secret material | Passwords, tokens, private keys | Excluded from generic bundles; rotate/reissue via workflow |

### 5.2. Ownership Questions

- Who is the data controller/owner?
- Who may request an export?
- Who approves it?
- Who bears the cost?
- Who verifies completeness?
- Who governs retention/deletion?
- Who handles data-subject or legal requests?
- Who keeps audit evidence?

The platform team operates export mechanisms without automatically becoming owner of every payload.

### 5.3. Retention Matrix

For each asset, record:
- Retention period.
- Legal hold behavior.
- Backup retention.
- Export retention.
- Deletion timeline.
- Residency constraints.
- Encryption/key lifecycles.
- Audit evidence.

Never retain data indefinitely simply because deletion is inconvenient.

### 5.4. Data Minimization

Export only what the use case requires:
- Migration.
- Recovery.
- Audits.
- Analytics.
- Legal obligations.

Minimizing unnecessary data cuts costs, exposure, and transfer times.

## 6. Export Architecture and Independent Data Paths

### 6.1. Components

- Export API/agents.
- Schedulers/event triggers.
- Snapshot or extraction coordinators.
- Transformation/normalization layers.
- Manifest generators.
- Encryption/signing services.
- Independent object storage/archives.
- Audit logs.
- Validation/restore runners.
- Monitoring/alerting.

### 6.2. Decoupling Export Destinations from Failure Domains

If export buckets, credentials, and key management sit inside the same platform/provider account, an account-level incident can wipe out both source and exports.

Consider:
- Dedicated destination accounts/subscriptions.
- Organization-controlled storage.
- Separate credentials/roles.
- Independent key ownership.
- Cross-region/cross-provider replication per policy.
- Immutable retention for audits/backups where warranted.

### 6.3. Export Flow

~~~mermaid
flowchart TD
    A["Export schedule or approved request"] --> B["Resolve owner, scope and classification"]
    B --> C["Authorize and create export job"]
    C --> D["Capture consistent snapshot or change window"]
    D --> E["Extract data, metadata and configuration"]
    E --> F["Normalize, redact and package"]
    F --> G["Generate manifest, checksums and signature"]
    G --> H["Encrypt and transfer to independent destination"]
    H --> I["Verify object count, checksums and schema"]
    I --> J["Record audit evidence and export status"]
    J --> K["Run restore/import validation"]
~~~

### 6.4. Export Path Health

Monitor:
- Last successful export.
- Data freshness.
- Export lag.
- Failed partitions.
- Checksum failures.
- Destination capacity.
- Key expirations.
- Permission failures.
- Restore test results.
- Export costs.

An export job reporting API success while missing partitions or failing decryption is still a failure.

## 7. Export Contracts, APIs, and Formats

### 7.1. API Contract

Export APIs must define:
- Authentication/authorization.
- Scope and filters.
- Snapshot tokens.
- Pagination/cursors.
- Schema versions.
- Async job statuses.
- Retries/resume.
- Rate limits.
- Error codes.
- Expiration.
- Download destinations.
- Audit fields.

### 7.2. Async Exports

For large datasets, use asynchronous jobs:
1. Consumer submits export request.
2. API returns an export job ID.
3. Job captures snapshot and partitions.
4. Consumer polls or subscribes to events.
5. Upon completion, returns manifest and time-limited access.
6. Consumer verifies checksums/signatures.
7. Job metadata writes to audit logs.

Never hold HTTP connections open across multi-hour exports.

### 7.3. Pagination and Partitioning

- Stable ordering keys.
- Opaque cursors/tokens.
- Bounded page sizes.
- Snapshot consistency.
- Clean partition boundaries.
- Retry-safe downloads.
- Duplicate detection.
- Deleted-record/tombstone handling.

Offset pagination over live mutating datasets risks skipping or duplicating records.

### 7.4. Schema Evolution

- Schema IDs/versions.
- Field types and semantics.
- Required/optional rules.
- Default behaviors.
- Unknown-field handling.
- Backward/forward compatibility.
- Migration notes.
- Deprecation timelines.

Consumers must never have to guess meaning from field names.

### 7.5. Sample Export Manifest

~~~yaml
apiVersion: platform.example.org/v1
kind: ExportManifest
metadata:
  exportId: exp-2026-12-01-001
  createdAt: "2026-12-01T02:00:00Z"
spec:
  source:
    platform: internal-developer-platform
    tenant: product-domain-a
  scope:
    services:
      - orders-api
      - payments-api
    categories:
      - catalog
      - configuration
      - artifacts
  schemaVersion: "2"
  snapshot:
    consistency: point-in-time
    capturedAt: "2026-12-01T02:00:00Z"
  destination:
    storageRef: organization-controlled-export
  encryption:
    mode: envelope-encryption
    keyRef: org-export-key-v3
  objects:
    - path: catalog/services.json
      format: json
      records: 42
      sha256: "example-checksum"
    - path: config/policies.yaml
      format: yaml
      records: 12
      sha256: "example-checksum"
  validation:
    status: pending
~~~

This is an illustrative structure. Checksums must be computed from actual bytes; never use placeholders when signing off on production exports.

## 8. Point-in-Time Consistency and Incremental Exports

### 8.1. The Consistency Problem

If the catalog exports at 10:00, databases snapshot at 10:15, and IAM metadata extracts at 10:45, the bundle can describe contradictory state:
- A service changed owners while database metadata shows the old owner.
- A resource was deleted while the catalog still references it.
- A secret rotated while exported configs hold the prior version.
- Deployment metadata references an artifact absent from the bundle.

### 8.2. Consistency Strategies

- Point-in-time snapshots.
- Quiescing/freezing writes during cutover windows.
- Database transaction snapshots.
- Change data capture (CDC).
- Event sequences/watermarks.
- Versioned object manifests.
- Cross-system reconciliation.

Not all systems support global transactions. Document exact consistency levels and known gaps.

### 8.3. Full vs. Incremental Exports

- Full exports establish complete baselines.
- Incremental exports capture deltas since a watermark/checkpoint.
- Periodic full snapshots detect drift and simplify recovery.
- Incremental streams require ordering, deduplication, and replay semantics.

### 8.4. Watermarks

Every incremental export records:
- Start/end cursors.
- Source transaction/time boundaries.
- Event sequences.
- Schema versions.
- Partition statuses.
- Retry checkpoints.
- Last committed watermarks.

Advance watermarks only after all required partitions confirm and manifests commit.

### 8.5. Delete/Tombstone Semantics

Exports must distinguish:
- New records.
- Updated records.
- Hard-deleted records.
- Soft deletes.
- Retention expirations.
- Resource decommissions.
- Removed relationships.

Exporting only currently active rows leaves deleted data lingering on targets.

## 9. Exporting Catalog, Resource Metadata, and Dependency Graphs

### 9.1. Service Catalog Export

Include:
- Service IDs/names.
- Descriptions/domains.
- Owners/teams/contacts.
- Lifecycle states.
- Environments/regions.
- Criticality/support tiers.
- SLO/SLI references.
- API and template versions.
- Data classifications.
- Dependencies/dependents.
- Resource references.
- Repository links.
- Runbook/doc links.

### 9.2. Resource Inventory

Each resource needs:
- Stable source ID.
- Provider/resource type.
- Region/account/project.
- Environment.
- Tags/labels.
- Owner/service ID.
- Created/updated timestamps.
- Lifecycle status.
- Dependencies.
- Configuration references.
- Exportability/portability status.

### 9.3. Dependency Graph

Migration ordering depends on the graph:
- Identities/secrets.
- Networks/DNS.
- Shared data services.
- Runtimes/clusters.
- Platform APIs/workflows.
- Applications.
- Observability/support.

Export graphs with stable IDs and relationship types rather than flat lists.

### 9.4. Detecting Orphaned Assets

Before exiting, locate:
- Resources without owners.
- Services without repositories.
- Secrets without consumers.
- DNS records without workloads.
- Storage objects without retention owners.
- Alerts without contacts.
- Artifacts without release references.

Orphaned assets need owner confirmation to migrate, archive, or delete.

## 10. Exporting Source Code, Templates, Configuration, and Artifacts

### 10.1. Source Repositories

- Mirror repositories per policy.
- Retain branches, tags, and commit history as required.
- Preserve submodules/LFS objects.
- Export repository permissions/memberships as metadata.
- Export issue/PR history if needed for audits.
- Verify signed commits/tags where applicable.

### 10.2. Templates and Scaffolding

- Template sources.
- Template versions and metadata.
- Input schemas.
- Hooks/actions.
- Generated project examples.
- Dependency versions.
- Licenses/ownership.
- Compatibility matrices.
- Migration notes.

### 10.3. Configuration and Policies

Export:
- Declarative manifests.
- Environment configurations.
- Policy sources and versions.
- Admission rules.
- Quota definitions.
- Network intent.
- Deployment configurations.
- Feature flag metadata.

Never include secret values inside configuration bundles.

### 10.4. Build Artifacts

- Container images.
- Package artifacts.
- SBOMs.
- Signatures/attestations.
- Build provenance.
- Artifact digests.
- Registry metadata.
- Retention labels.

Preserve digests and signatures to verify artifacts remain untampered when copied across registries.

### 10.5. Toolchain Portability

Document:
- Required CLI/tool versions.
- Build runner assumptions.
- Registry protocols.
- Plugin dependencies.
- Proprietary actions.
- License constraints.
- Runtime assumptions.

Source code may be portable while pipelines remain locked to proprietary runners or marketplace actions.

## 11. Exporting Databases, Object Stores, and Event Streams

### 11.1. Relational Databases

Options:
- Logical SQL dumps.
- Native backups.
- Snapshots.
- CDC/replication.
- Table-level exports.
- Schema-only exports.

Verify:
- Engine/version compatibility.
- Extensions.
- Collations/encodings.
- Sequences.
- Large objects.
- Stored procedures.
- Roles/grants.
- Partitioning.
- Transaction consistency.
- Referential integrity.

### 11.2. Object Storage

Export:
- Object bytes.
- Keys/paths.
- Version IDs.
- Metadata/tags.
- Content types.
- Retention/legal holds.
- Encryption metadata.
- Checksums.
- Multipart/large object structures.

Account for object versioning, delete markers, lifecycle rules, and access controls.

### 11.3. Event Streams

Exports may include:
- Topic/stream definitions.
- Partition counts.
- Retention settings.
- Schema registry records.
- Consumer group metadata.
- Offsets/checkpoints.
- Event payloads where retention and privacy allow.
- Ordering/partition-key semantics.

Never assume event streams replay indefinitely. Verify retention, ordering, and idempotency needs.

### 11.4. Data Validation

- Record counts.
- Checksums.
- Schema validation.
- Referential integrity.
- Aggregate totals.
- Sampling.
- Business invariants.
- Duplicate/missing records.
- CDC lag.
- Consumer replay tests.

Business owners must verify semantic correctness alongside infrastructure checks.

## 12. Secrets, Identities, and Encryption Keys

### 12.1. Secrets Are Not Ordinary Export Data

Generic export bundles must exclude plaintext:
- Passwords.
- API tokens.
- Private keys.
- Client secrets.
- Database credentials.
- Signing keys.
- Recovery codes.

Export metadata only:
- Secret references/IDs.
- Owning services.
- Purpose.
- Rotation policies.
- Expiries.
- Consumer identities.
- Key versions/references.
- Reissue/recreation procedures.

### 12.2. Reissue/Rotate Instead of Copying Secrets

When switching platforms:
1. Stand up target identity/secret stores.
2. Issue fresh credentials.
3. Update workload bindings.
4. Test access.
5. Cut over.
6. Revoke old credentials.
7. Audit rotations.

Where legal/technical mandates require transferring key material, follow approved key-migration processes with HSM/KMS controls.

### 12.3. Identity Mapping

Cloud IAM roles, service accounts, workload identities, and group memberships rarely translate verbatim across providers. Maintain mappings:
- Source principal.
- Target principal.
- Required permissions.
- Resource scopes.
- Owner/approver.
- Expiry.
- Validation test.

Never broaden privileges merely to simplify migration.

### 12.4. Key Management

Clarify:
- Who controls encryption keys?
- Are keys exportable?
- Are HSM-backed/non-exportable keys involved?
- Does key escrow/recovery exist?
- What are rotation and revocation steps?
- Can data still decrypt post-contract termination?
- Does the target support the algorithms/key sizes?

Never promise portability of encrypted data if the organization cannot access the required keys.

## 13. Infrastructure State and Resource Reconstruction

### 13.1. IaC Source Differs from State

- IaC source declares desired resources.
- State maps resource addresses to provider objects.
- Provider IDs may be invalid on the target.
- State files often hold sensitive values.

Export both source and state under appropriate access controls, keeping state files out of general bundles.

### 13.2. State Export Controls

- Encrypt at rest and in transit.
- Restrict access.
- Record state versions/serials.
- Lock state during snapshots.
- Verify checksums.
- Retain recovery copies.
- Test imports/migrations in isolated workspaces.
- Clean stale provider references only via controlled migrations.

### 13.3. Reconstruct Instead of Copying

Many resources should be recreated fresh:
- Network topologies.
- Managed identities.
- Cluster objects.
- Provider-managed databases.
- Certificates.
- Load balancers.
- Cloud-specific policies.

Use declarative source and mappings to provision equivalent target infrastructure, then migrate data and workloads.

### 13.4. Resource Mapping Matrix

| Source resource | Target equivalent | Transfer approach | Validation |
| --- | --- | --- | --- |
| Managed Kubernetes | Target Kubernetes | Recreate cluster, redeploy workloads | Runtime conformance |
| Managed PostgreSQL | Target PostgreSQL | Logical/native migration | Counts, constraints, app tests |
| Cloud IAM roles | Target workload identities | Recreate least-privilege mappings | AuthZ tests |
| Object storage buckets | Target object stores | Bulk copy + delta sync | Checksums, metadata |
| Provider secrets | Target secret managers | Reissue/rotate | Workload access |
| Managed queues | Target brokers | Recreate topology, replay required events | Ordering/consumer tests |
| Provider monitoring | Portable telemetry stacks | Export rules/dashboards, reconfigure agents | Alert and SLO tests |

## 14. Identifying Lock-In and Portability Tiers

### 14.1. Lock-In Dimensions

- Data formats/APIs.
- Managed service semantics.
- Proprietary workflow engines.
- IAM and policy syntax.
- Networking.
- Observability backends.
- CI/CD runners/actions.
- Artifact registries.
- Billing/quota models.
- Provider support and contracts.
- Operational skillsets.

### 14.2. Portability Classification

| Level | Meaning | Examples |
| --- | --- | --- |
| P0 — Exportable | Extractable in documented formats | Markdown, JSON, Git source |
| P1 — Portable | Runs across targets with minor edits | OCI images, OpenAPI, Terraform modules |
| P2 — Convertible | Requires transformation/mapping | IAM policies, managed database configs |
| P3 — Reconstructable | Rebuilt from source/config, not copied verbatim | Clusters, networks, managed identities |
| P4 — Provider-bound | Relies on proprietary features or non-exportable keys | Proprietary service behavior, HSM keys |

### 14.3. Portability Register

Every capability should track:
- Portability level.
- Export interface.
- Export frequency.
- Target alternatives.
- Conversion effort.
- Non-portable dependencies.
- Key/identity constraints.
- Estimated migration time/cost.
- Owner.
- Last test date.

### 14.4. Do Not Eliminate Every Provider-Specific Feature

Provider-specific services often bring major reliability, security, or cost advantages. The goal is not avoiding all lock-in—it is understanding lock-in, retaining data access, maintaining alternatives, and making deliberate trade-offs.

## 15. Exit Triggers and Decision Governance

### 15.1. Triggers Prompting Exit Assessments

- Major provider contract or pricing changes.
- Service end-of-life or falling support quality.
- Failing data residency or compliance mandates.
- Prolonged reliability/SLO misses.
- Strategic architecture shifts.
- M&A or organizational divestitures.
- Unmitigable security risks.
- Platform capabilities no longer fitting workloads.
- Vendor lock-in exceeding risk appetite.
- Replacing an internal platform.

### 15.2. Exit Decisions Are Never Purely Technical

Involve:
- Executive/business sponsors.
- Platform product owners.
- Service/data owners.
- Security/privacy/legal.
- Infrastructure/FinOps.
- Procurement/vendor management.
- Application consumer representatives.
- Operations/support owners.

### 15.3. Exit Assessment

Evaluate:
- Scope/workloads.
- Data volumes/sensitivity.
- Dependencies.
- Portability tiers.
- Target readiness.
- Migration effort.
- Dual-run costs.
- Contract termination notices.
- Support overlap.
- Regulatory obligations.
- Rollbacks/fallbacks.
- Data deletion evidence.

### 15.4. Decision Record

Document:
- Exit rationale.
- Alternatives considered.
- Approved scope.
- Target environment.
- Decision owner.
- Risk acceptance.
- Budget/capacity.
- Timeline.
- Success criteria.
- Stop/rollback conditions.
- Contract/data deletion obligations.

## 16. Exit Plan Lifecycle and Phases

~~~mermaid
flowchart TD
    A["Trigger or scheduled exit review"] --> B["Assess scope, risks and portability"]
    B --> C["Approve target, budget and decision owners"]
    C --> D["Inventory and baseline source data"]
    D --> E["Build and test export path"]
    E --> F["Prepare target platform and mappings"]
    F --> G["Bulk export and initial migration"]
    G --> H["Incremental sync and reconciliation"]
    H --> I["Cutover readiness decision"]
    I --> J{"Acceptance criteria pass?"}
    J -->|No| H
    J -->|Yes| K["Cut over traffic and operations"]
    K --> L["Observe target and retain rollback window"]
    L --> M["Decommission source and verify deletion"]
    M --> N["Close contracts and archive evidence"]
~~~

### 16.1. Phase 0 — Readiness

- Exit inventory.
- Portability register.
- Data classifications.
- Export contracts.
- Independent destinations.
- Target platform options.
- Exit owners and decision rights.

### 16.2. Phase 1 — Target Preparation

- Networking/DNS.
- Identity and access.
- Runtimes/clusters.
- Databases/storage.
- CI/CD and registries.
- Secrets and keys.
- Monitoring/logging.
- Support/on-call.
- Runbooks and catalogs.

### 16.3. Phase 2 — Initial Export/Migration

- Freeze schema/config versions.
- Capture consistent baselines.
- Export source data.
- Transfer artifacts.
- Transform incompatible formats.
- Load targets.
- Verify checksums and semantic invariants.

### 16.4. Phase 3 — Delta Sync

- Enable CDC/event replication where applicable.
- Track lag/watermarks.
- Reconcile updates/deletes.
- Validate targets continuously.
- Keep source authoritative until cutover.
- Test rollbacks.

### 16.5. Phase 4 — Cutover

- Announce maintenance/change windows.
- Freeze or throttle writes as needed.
- Capture final deltas.
- Apply final updates.
- Verify critical journeys.
- Switch DNS/routing/credentials.
- Confirm target observability and on-call.
- Mark source read-only or stop writes.

### 16.6. Phase 5 — Stabilization and Exit

- Watch SLOs and error rates.
- Honor rollback windows.
- Fix surfaced defects.
- Confirm consumer acceptance.
- Decommission old integrations.
- Revoke credentials.
- Retain mandated records.
- Delete data per contract/policy.
- Close provider agreements and archive evidence.

## 17. Migration Runbooks and RACI

### 17.1. Roles

| Role | Responsibility |
| --- | --- |
| Executive sponsor | Business decision, funding, and risk |
| Exit/migration lead | End-to-end plan, dependencies, and status |
| Platform owner | Source platform exports and shutdown |
| Data owner | Data scope, integrity, and retention sign-off |
| Application owner | Workload readiness and business validation |
| Infrastructure owner | Target resources, networking, and runtimes |
| Security authority | Identity, keys, threats, and control approvals |
| Legal/procurement | Contracts, residency, and deletion clauses |
| FinOps | Spend, dual-run budgets, and termination |
| Operations/incident commander | Cutover, support, and rollback coordination |
| Consumer representative | Developer workflow acceptance |

### 17.2. Sample RACI

| Activity | Exit lead | Platform | Data/App owner | Infra | Security/Legal |
| --- | --- | --- | --- | --- | --- |
| Define exit scope | A/R | C | C | C | C |
| Inventory platform assets | C | A/R | R | R | C |
| Approve data scope | C | C | A/R | I | C |
| Build export path | C | A/R | R | C | C |
| Prepare target | C | C | C | A/R | C |
| Validate business data | C | C | A/R | C | C |
| Approve security controls | I | C | C | C | A/R |
| Execute cutover | A | R | R | R | C |
| Approve final acceptance | A | C | R | C | C |
| Verify deletion/contract closure | C | R | C | I | A/R |

Every activity needs one accountable owner. Tailor the table to real organizational authorities.

### 17.3. Migration Runbook Fields

- Change/exit ID.
- Source/target environments.
- Scope and exclusions.
- Data classification.
- Owners and contacts.
- Preconditions.
- Export snapshot ID.
- Schema versions.
- Transfer method.
- Validation evidence.
- Cutover timeline.
- Stop conditions.
- Rollback steps.
- Communication plan.
- Support coverage.
- Final acceptance.
- Deletion/retention evidence.

### 17.4. Handoffs Across Teams

Receiving teams must receive:
- Data manifests.
- Resource mappings.
- Dependencies.
- Access and key ownership.
- Runbooks.
- SLO/support profiles.
- Known issues.
- Incident histories.
- Backup/restore evidence.
- Open risks.
- Contact routes.

Merely reassigning a ticket or updating an owner field does not finish a migration handoff.

## 18. Validation, Reconciliation, and Acceptance Criteria

### 18.1. Technical Validation

- Export jobs completed.
- All partitions present.
- Checksums match.
- Schemas valid.
- Object counts match.
- Referential integrity passes.
- Artifact digests/signatures verified.
- Resource mappings resolved.
- Secrets reissued and access tested.
- Audit evidence preserved.

### 18.2. Business Validation

- Applications read/write expected data.
- Transaction totals reconcile.
- User journeys pass.
- Event consumers resume properly.
- Zero unexpected duplicate/lost records.
- Data classifications/retention preserved.
- Service owners sign off on outcomes.

### 18.3. Operational Validation

- Alerts route to target owners.
- On-call schedules active.
- Runbooks current.
- Backups/restores verified.
- SLO dashboards live.
- Support contacts accurate.
- Incident processes tested.
- Costs/quotas monitored.

### 18.4. Acceptance Matrix

| Area | Example acceptance criteria | Evidence |
| --- | --- | --- |
| Data completeness | Required record/object counts reconcile | Export/load reports |
| Integrity | Checksums and business invariants pass | Validation report |
| Configuration | Critical configs mapped and reviewed | Config diff |
| Identity | Workload least-privilege tests pass | Auth tests/audits |
| Runtime | Workloads healthy under target load | Smoke/load tests |
| Observability | Alerts and dashboards operate | Test events |
| Operations | On-call and runbooks accepted | Handoff record |
| Compliance | Retention/residency controls preserved | Approvals/evidence |
| Cost | Target spend stays within approved bounds | FinOps forecast |
| Consumer experience | Critical developer journeys pass | Acceptance sign-off |

### 18.5. Reconciliation

- Compare counts and aggregates.
- Compare records changed post-watermark.
- Detect orphaned references.
- Verify deletes/tombstones.
- Resolve conflicts.
- Log exceptions.
- Obtain data owner sign-off.

Never rely on raw row counts alone when data transformations alter representation. Verify business invariants.

## 19. Cutover, Rollback, and Fallback

### 19.1. Cutover Readiness Gate

Before switching:
- Target capacity and quotas ready.
- Export lag within threshold.
- Final snapshots verified.
- Identities/secrets tested.
- DNS/routing plans ready.
- Application smoke tests green.
- Support/on-call staffed.
- Rollback paths tested.
- Consumers notified.
- Decision authorities available.

### 19.2. Cutover Patterns

- Big bang: cut over inside a maintenance window.
- Blue/green: source and target coexist, traffic shifts.
- Canary: migrate a subset of consumers/workloads.
- Domain-by-domain: move service groups sequentially.
- Read replica/CDC: sync data first, then promote target.
- Strangler: shift capabilities one by one off the old platform.

Pick patterns based on consistency, write behavior, dependencies, and rollback feasibility.

### 19.3. Rollback Criteria

- Data validation fails.
- Critical user journeys fail.
- Error rates/SLOs breach thresholds.
- Incorrect identities/permissions.
- Excessive replication lag.
- Target misses capacity/performance targets.
- Support/on-call unready.
- Security/compliance gates fail.

### 19.4. Rollback Is Not Always Flipping DNS

Once the target accepts writes, the source turns stale. Define:
- Write authority per stage.
- Whether reverse replication is supported.
- Conflict resolution rules.
- Acceptable data loss windows.
- Read-only modes.
- Pre-revert reconciliation.
- Rollback decision owners.

### 19.5. Fallback When Reverting Is Impossible

If the source is already decommissioned or the provider blocks reverse sync:
- Is an independent recovery environment available?
- Is the final snapshot intact?
- Are export deltas preserved?
- Can read-only service restore quickly?
- Which business continuity plans apply?
- Who signs off on data loss or RTO deviations?

Document these limits clearly before cutover.

~~~mermaid
sequenceDiagram
    participant Lead as Migration lead
    participant Source as Source platform
    participant Target as Target platform
    participant Owners as Data and service owners
    Lead->>Source: Freeze or restrict writes
    Source-->>Lead: Confirm final snapshot and watermark
    Lead->>Target: Apply final delta and reconcile
    Target-->>Owners: Run technical and business validation
    alt Acceptance criteria pass
        Owners-->>Lead: Approve cutover
        Lead->>Target: Enable writes and production traffic
        Lead->>Source: Keep read-only during rollback window
    else Acceptance criteria fail
        Owners-->>Lead: Reject cutover with evidence
        Lead->>Source: Restore source write authority
        Lead->>Target: Stop writes and preserve evidence
    end
~~~

## 20. Retention, Deletion, and Contract Closure

### 20.1. Data Retention After Exit

Identify:
- Records kept for audits.
- Records under legal hold.
- Backup expirations.
- Log/telemetry retention.
- Support/incident histories.
- Personal data deletions.
- Residual provider copies.
- Encryption key destruction.
- Deletion evidence.

### 20.2. Deletion Process

1. Inventory data remaining on source.
2. Classify retention/legal holds.
3. Obtain data/legal owner approvals.
4. Confirm export/restore acceptance.
5. Revoke access and credentials.
6. Delete active data.
7. Expire backups per policy/contract.
8. Request provider deletion certificates where available.
9. Archive audit trails.
10. Verify zero active integrations linger.

### 20.3. Cryptographic Erasure

In some architectures, destroying encryption keys renders data permanently unreadable. Use this only when:
- Key scope is thoroughly mapped.
- Unrelated data stays unaffected.
- Legal holds/retention rules are cleared.
- Backup/key copies are accounted for.
- Proper authority approves.
- Evidence is logged.

### 20.4. Contract Closure

Verify:
- Notice periods.
- Data export rights.
- Exit assistance clauses.
- Egress/transfer fees.
- Data deletion certification.
- Transitional support terms.
- License termination dates.
- Subprocessor obligations.
- Audit rights.
- Final invoices/usage.
- Access revocation.

Never sign deletion confirmations before verifying retention and legal holds.

## 21. Security and Governance of Export Paths

### 21.1. Export Authorization

- Scope-based permissions.
- Separation of duties.
- Approvals for sensitive exports.
- Time-bound credentials.
- Destination allowlists.
- Audit every export.
- Rate limits/abuse controls.
- Dual control for key operations.

### 21.2. Integrity and Authenticity

- Checksums.
- Digital signatures.
- Manifests.
- Timestamps.
- Source identities.
- Schema versions.
- Export job IDs.
- Immutable audit trails.

### 21.3. Supply-Chain Integrity

For source/artifacts:
- Preserve commit hashes.
- Verify signatures.
- Retain SBOMs/provenance.
- Copy registry digests.
- Validate package checksums.
- Record build origins.
- Re-scan artifacts at targets.

### 21.4. Data Leakage Prevention

- Mask/redact where appropriate.
- Isolate restricted datasets.
- Verify destination owners.
- Use private transfer channels.
- Expire temporary links.
- Never attach large sensitive exports to emails.
- Monitor unexpected export volumes.
- Alert on unusual access patterns.

### 21.5. Provider Exit Assistance

Contracts should specify:
- Export APIs/formats.
- Assistance windows.
- Data access during transition.
- Rate limits.
- Egress fees.
- Schema docs.
- Deletion certificates.
- Audit cooperation.
- Subprocessor handling.
- Support contacts.

## 22. Rehearsing Exports and Exit Readiness

### 22.1. Never Wait Until a Real Exit

Drills can exercise:
- Exporting a service catalog domain.
- Restoring databases into sandboxes.
- Rebuilding workloads from Git/IaC.
- Copying OCI artifacts to another registry.
- Recreating IAM bindings.
- Validating docs/support contacts.
- Simulating unavailable provider APIs.
- Testing independent storage access.

### 22.2. Exercise Levels

| Level | Exercise | Reference cadence |
| --- | --- | --- |
| L0 | Metadata/API export check | Monthly |
| L1 | Restore sample dataset | Quarterly |
| L2 | Rebuild representative workload | Semi-annually |
| L3 | Domain migration/cutover simulation | Annually or risk-driven |
| L4 | Full provider exit rehearsal | By criticality/contract |

Cadences are illustrative; tune to risk, data volume, and contracts.

### 22.3. Exit Drill Scenario

- Provider API goes unreachable.
- Independent export destination remains live.
- Team stands up target resources from IaC.
- Databases restore/replay.
- Identities reissue.
- Applications deploy.
- Simulated DNS cutover runs.
- SLOs and support routes tested.
- Data reconciliation finishes.

### 22.4. Drill Outputs

- Actual export duration.
- Missing assets.
- Data loss/lag.
- Restore success.
- Manual steps required.
- Required skillsets.
- Costs incurred.
- Achieved RTO/RPO.
- Contract gaps.
- Corrective actions and owners.

### 22.5. Exit Readiness Scorecard

Never hide critical gaps behind a rolled-up average. Report separately:
- Export completeness.
- Restore success.
- Portability tiers.
- Dependency coverage.
- Key access/reissue readiness.
- Target platform readiness.
- Operational handoffs.
- Contract/legal readiness.
- Data deletion evidence.

## 23. Portability Metrics and Economics

### 23.1. Export Metrics

- Export success rate.
- Export freshness/lag.
- Export duration.
- Data volume/throughput.
- Checksum/schema failures.
- Missing partition rate.
- Restore/import success.
- Cost per export/GB.
- Failed job recovery time.

### 23.2. Portability Metrics

- Share of critical assets with documented exports.
- Share of data schemas documented.
- Share of workloads rebuildable from source/IaC.
- Share of artifacts mirrored.
- Count of provider-bound dependencies.
- Estimated migration effort by capability.
- Exit drill pass rate.
- Time to restore target workloads.

### 23.3. Exit Readiness Metrics

- Inventory completeness.
- Named data/resource owners.
- Tested target mappings.
- Key/identity migration readiness.
- Contract exit clause coverage.
- RPO/RTO achieved in drills.
- Unresolved critical blockers.
- Data deletion evidence completeness.

### 23.4. Cost Metrics

- Data egress/transfer fees.
- Dual-run spend.
- Target platform costs.
- Migration engineering effort.
- Provider exit assistance fees.
- Archiving/retention spend.
- License overlaps.
- Decommissioning savings.

### 23.5. Do Not Optimize Portability at All Costs

Excessive abstraction can:
- Forfeit valuable provider-specific features.
- Inflate operational complexity.
- Degrade performance.
- Create lowest-common-denominator platforms.
- Raise maintenance burdens.

Adopt provider-specific capabilities when benefits justify them—while logging portability tiers, alternatives, exit costs, and owners.

## 24. Case Study: Exiting a Managed IDP Capability

**Illustrative context:** Hai Dang Corp runs 20 application teams on an IDP built on managed PostgreSQL, managed Kubernetes, provider IAM, a proprietary workflow engine, and a cloud registry. Leadership decides to move one business domain to a new infrastructure account due to shifting data residency and cost models.

### 24.1. Scope

- 12 production services.
- 18 PostgreSQL databases.
- 6 object storage buckets.
- 30 container images.
- Service catalog metadata.
- Deployment manifests and pipeline definitions.
- IAM/secret bindings.
- Runbooks, SLOs, and support contacts.

### 24.2. Portability Assessment

| Asset | Portability | Action |
| --- | --- | --- |
| Git source | P1 | Mirror repositories |
| Container images | P1 | Copy OCI digests/signatures |
| Service catalog | P0 | Export JSON and validate relationships |
| Database data | P2 | Logical replication/restore |
| IAM roles | P2 | Recreate least-privilege mappings |
| Managed Kubernetes | P3 | Rebuild target cluster |
| Proprietary workflows | P2/P3 | Rewrite to target orchestrator |
| Secrets | P2 | Reissue and rotate |
| Provider monitoring | P2 | Recreate dashboards/alerts |

### 24.3. Migration Plan

1. Appoint exit lead and domain owners.
2. Inventory all services, resources, and dependencies.
3. Confirm target regions/data residency.
4. Stand up export path to organization-controlled storage.
5. Mirror source and artifacts.
6. Provision target networks/runtimes/identities.
7. Restore database baselines.
8. Enable CDC and incremental sync.
9. Rebuild deployment workflows.
10. Validate service catalog, SLOs, and support profiles.
11. Run representative workload rehearsals.
12. Freeze writes in cutover window.
13. Apply final deltas and reconcile.
14. Switch traffic and verify business journeys.
15. Observe across the rollback window.
16. Decommission legacy resources and verify deletion.

### 24.4. Acceptance Criteria

- Database records and business totals reconcile.
- Required images verified by digest.
- Workload identity least-privilege tests pass.
- Critical service journeys meet SLOs.
- Incidents route to target on-call.
- Runbooks and docs reflect target architecture.
- Zero unresolved critical dependencies on old platform.
- Data owner and application owners approve.
- Deletion/retention evidence logged.

### 24.5. Lessons

- Export paths were built ahead of the exit decision.
- Resource inventories and dependency graphs dictated migration order.
- Secrets were reissued rather than copied in plaintext.
- Proprietary workflows demanded rewriting and testing—never simple file exports.
- Data owners verified business integrity.
- Operations/support transitioned alongside workloads.
- Sources decommissioned only post-acceptance and rollback-window closure.

## 25. Practical Exercise: Designing an Export Path and Exit Plan

**Illustrative context:** An organization runs an IDP for 35 application teams providing:
- Service catalog.
- Git templates.
- Provisioning API.
- Managed PostgreSQL.
- Kubernetes deployments.
- Secrets manager.
- CI/CD runners.
- Observability.
- Policy-as-code.

A provider announces deprecation of a managed workflow service in nine months. Some datasets carry 7-year retention, and certain workloads require 24x7 uptime.

### 25.1. Tasks

1. Build a data/resource inventory.
2. Classify sensitivity, ownership, retention, and residency.
3. Define export scope and exclusions.
4. Design export APIs/manifests/schemas.
5. Pick full/incremental snapshot strategies.
6. Design independent destinations and encryption.
7. Specify secrets, IAM, and state handling.
8. Build a portability register per capability.
9. Map source resources to targets.
10. Define exit triggers, sponsors, and decision authority.
11. Draft a phased migration plan and RACI.
12. Write validation/reconciliation criteria.
13. Design cutover/rollback/fallback plans.
14. Specify contract/deletion/legal obligations.
15. Design exit drills and metrics.
16. Estimate migration, dual-run, and egress costs.
17. Draft a 9-month timeline with milestones and risk gates.

### 25.2. Solution Guidance

- Begin with a provider deprecation inventory and dependency graph.
- Prioritize data exports and workflow replacements early against the 9-month clock.
- Run full export baselines followed by incremental sync.
- Build target workflows and test on representative services.
- Reissue secrets, recreate IAM, and verify access.
- Place 7-year retention records into an archive plan signed off by legal/data owners.
- Never decommission sources before target acceptance passes.
- Preserve rollback windows and clarify write authority.
- Budget egress, dual-run, and support overlap costs.
- Rehearse at least one critical service before production cutover.

## 26. Checklist for Maintaining Export Paths and Exit Readiness

| Question | Required evidence |
| --- | --- |
| Are export purpose and scope clear? | Export contract |
| Is the data/resource inventory complete? | Inventory registry |
| Does every dataset/resource have an owner? | Ownership metadata |
| Are classification/retention/residency clear? | Data governance record |
| Are export formats/schemas versioned? | Schema registry/docs |
| Do APIs support snapshots/pagination/retries? | Contract tests |
| Are full and incremental exports tested? | Export job evidence |
| Are deletes/tombstones represented? | CDC/reconciliation tests |
| Are manifests/checksums/signatures present? | Export manifest |
| Are destinations independent failure domains? | Storage/security architecture |
| Do encryption/access controls pass review? | Security review |
| Are secrets reissued/rotated safely? | Identity migration plan |
| Is infrastructure state protected? | State export procedure |
| Can artifacts/source/configs be retrieved? | Mirror and digest evidence |
| Is the dependency graph exported? | Catalog/dependency bundle |
| Is provider lock-in classified? | Portability register |
| Do target mappings have owners? | Migration mapping |
| Are exit triggers/decision authorities clear? | Exit decision record |
| Are RACI and migration leads assigned? | Approved plan |
| Has target readiness been verified? | Readiness report |
| Do data integrity/business invariants pass? | Reconciliation report |
| Do cutover and rollback have explicit conditions? | Tested runbook |
| Do support/on-call transition with workloads? | Accepted handoff |
| Are legal/contract exit terms clear? | Contract review |
| Is retention/deletion evidence captured? | Deletion certificate/audit |
| Have exit drills been rehearsed? | Exercise report |
| Did drills achieve RPO/RTO? | Recovery evidence |
| Are egress/dual-run costs forecasted? | FinOps plan |
| Do critical gaps have owners/deadlines? | Risk/action register |
| Have consumers been notified? | Migration communication |
| Is a post-exit review scheduled? | Closure plan |

## 27. Key Takeaways

- Data export paths must be maintained throughout the platform lifecycle—never postponed until provider departure.
- Export, backup/restore, portability, migration, and exit are related capabilities serving distinct goals.
- Inventories must cover payloads, metadata, resource relationships, source, IaC, state, artifacts, logs, policies, identities, and audit records.
- Every export contract requires scope, formats, schema versions, snapshot consistency, pagination, checksums, encryption, access controls, and audits.
- Export destinations should sit outside platform/provider failure domains; test restores/imports regularly.
- Full snapshots and incremental exports require watermarks, retries, deduplication, and delete/tombstone semantics.
- Secrets never belong in generic export bundles as plaintext; prioritize reissuing/rotating identities and credentials.
- Classify provider-specific resources as portable, convertible, reconstructable, or provider-bound; document costs and migration paths.
- Exit plans require triggers, sponsors, owners, inventories, target mappings, budgets, timelines, acceptance criteria, and contract obligations.
- Migrations demand technical validation, business invariants, and operational readiness; raw record counts alone fall short.
- Cutovers must settle write authority, rollback criteria, reverse-sync limits, and fallbacks before execution.
- Decommission sources only after consumer acceptance, retention/legal obligations, and deletion evidence are satisfied.
- Rehearsing exports, restores, and exits turns portability into proven capability, lowers risk, and preserves organizational optionality.

**Self-check question:** A provider announces retirement of a managed workflow service in nine months. The IDP stores catalog records, provisioning state, database data, secret references, pipeline definitions, and incident histories. How would you define export scope, design snapshot/incremental paths, handle secrets/state, select target mappings, set acceptance/rollback criteria, and prove exit readiness?
