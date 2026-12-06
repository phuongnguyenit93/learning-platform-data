# Reconciling Architecture, Configuration, and Artifacts with the System About to Be Released

A release can have reviewed source code, a green pipeline, and complete architecture documentation yet still fail to reflect the system about to run in production. The built image may differ from the tested image; the manifest may point to a mutable tag; production configuration may diverge from reviewed configuration; a dependency or network rule may be missing from diagrams; or a database migration may be incompatible with the deploying application version. These discrepancies render release evidence unrepresentative of the actual system.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, reconciling architecture, configuration, and artifacts verifies that what was designed, reviewed, built, and tested is exactly what will be deployed. Teams must link source revision, build, artifact digest, configuration, infrastructure, dependencies, migrations, and deployment targets into a traceable release record. Operational Readiness Review (ORR) uses this evidence to assess consistency, detect drift, confirm operational conditions, and make go/no-go decisions.

The goal is not creating extra paperwork to pad a dossier. The goal is answering with evidence: what does this release candidate contain, where will it run, what components does it depend on, how is it configured, does it differ from the approved baseline, and who confirmed those differences.

## 1. What Is Reconciliation and Why Do It?

Reconciliation compares multiple sources describing the same system to determine whether they agree. For a release, sources typically include:

- Reviewed architecture and Architecture Decision Records (ADRs).
- Service catalog, dependency inventory, and topology.
- Infrastructure as Code (IaC), deployment manifests, and policies.
- Environment-specific configurations and feature flags.
- Source revisions, build records, and release manifests.
- Actual artifacts: container images, packages, binaries, charts, or bundles.
- SBOMs, signatures, provenance, and security scans.
- Database schemas/migrations and compatibility matrices.
- Deployment plans, runtime inventory, and live cluster/host state.
- Change records, test evidence, and approvals.

Each source answers a different piece. Architecture diagrams show intent and relationships; IaC shows declared infrastructure; release manifests identify artifacts; runtime inventory shows what is actually running. No single source alone proves the entire system aligns.

### Core Reconciliation Questions

- Which service and version are being released?
- Which source revision produced the artifact?
- Which artifact digest was tested and approved?
- Does the deployment manifest use that exact digest?
- Does the runtime target match the right cluster, account, region, namespace, and tenant?
- Does production configuration match the reviewed baseline?
- Are secret references and identities scoped to the right environment?
- Do dependencies, ports, routes, storage, and permissions stay within approved architecture?
- Are database migrations compatible with pre- and post-release versions?
- Are there unexplained manual changes or drift?
- What evidence confirms the release candidate was checked and who is accountable?

## 2. Distinguishing Intended, Declared, and Observed States

A common mistake is treating configuration files or diagrams as actual state. Separate at least three layers:

| Layer | Meaning | Example Sources |
|---|---|---|
| Intended state | Approved architectural and operational state | Architecture diagrams, ADRs, service contracts, target topology |
| Declared state | State declared for deployment | IaC, Helm/Kustomize manifests, Terraform plans, config repositories |
| Observed state | State that exists or is actually running | Cloud inventory, cluster APIs, runtime digests, effective configs, network policies |

Release readiness must compare all three. If intended state requires workloads in private subnets, declared state creates private subnets, yet observed state exposes a public endpoint, drift exists. If a manifest declares the right image digest while pods run another image, release evidence is insufficient.

### Reconciliation Model

~~~mermaid
flowchart TD
    A[Approved architecture and ADR] --> D[Reconciliation]
    B[Declared IaC and deployment config] --> D
    C[Release manifest and artifact evidence] --> D
    E[Observed infrastructure and runtime] --> D
    F[Tests, scans and change approvals] --> D
    D --> G{Consistent and approved?}
    G -->|Yes| H[Release readiness evidence]
    G -->|No| I[Drift or mismatch record]
    I --> J[Fix, approve exception or block]
    J --> D
~~~

The diagram illustrates the reconciliation loop. Observed state must be captured close to release time because inventory and runtime can change after earlier checks.

## 3. Identifying the Source of Truth for Each Information Type

Not all data shares one authoritative source. Define the authoritative source and owner for each type.

| Information | Common Authoritative Source | Owner |
|---|---|---|
| Service name, tier, and owner | Service catalog | Service owner |
| Architecture and trust boundaries | Approved architecture repo/ADRs | Architect/service owner |
| Dependencies and interfaces | Service catalog, contracts, and dependency inventory | Service/dependency owner |
| Infrastructure definitions | IaC repository and reviewed plans | Platform/infrastructure owner |
| Application configuration | Config repository/schema and environment overlays | Application/platform owner |
| Secret values | Secret manager/KMS | Security/platform owner |
| Secret references/versions | Deployment config and secret manager metadata | Service/platform owner |
| Source revision | Verified version control commit/tag | Development owner |
| Artifact identity | Registry digest and build record | Build/release owner |
| Artifact contents | SBOM, scan reports, and provenance | Security/release engineering |
| Database schema | Migration repository and schema registry if used | Data/database owner |
| Runtime state | Cluster/cloud/runtime inventory | Operations/platform owner |
| Release approval | Change/release record | Change approver |

Authoritative sources require versioning, access control, and change history. A file sent via chat or email attachment should not become a source of truth without version control and ownership.

### When Sources Conflict

Do not pick whichever source is most convenient. Record the mismatch, identify the owner of each source, and have an authorized decision-maker determine which source to fix. For example, if an ADR specifies two replicas while IaC provisions one, determine whether the design changed or IaC was missed.

### Recording the Baseline

Every release should reference concrete baselines:

- Architecture revision/ADR version.
- IaC commit or plan ID.
- Config revision.
- Release manifest version.
- Schema/migration version.
- Security policy version.

Do not write vaguely "per latest architecture." Specify the reviewed revision.

## 4. Reconciling Architecture and Topology

Architecture describes components, boundaries, and relationships. Reconciliation must verify that actual topology matches approved design and approved changes.

### Components to Inspect

- Services, workers, schedulers, and background processes.
- API gateways, ingress, load balancers, and service meshes.
- Databases, caches, object storage, search, and message brokers.
- Identity providers, IAM roles, service accounts, and trust relationships.
- Network segments, subnets, routes, firewalls, and security groups.
- DNS, certificates, TLS termination, and mTLS.
- Regions, availability zones, clusters, namespaces, and node pools.
- External APIs, SaaS, vendors, and partner integrations.
- Backup, replication, monitoring, and recovery components.

### Relationships to Verify

- Who calls whom, over which protocols and endpoints?
- Which trust boundaries do data flows cross?
- Which components receive sensitive data?
- Do dependencies have timeouts, retries, rate limits, and circuit breakers?
- Are there single points of failure or shared failure domains?
- Are there new outbound paths or inbound exposures?
- Are any resources or permissions broader than designed?
- Are there runtime components without an owner?

### Diagrams Must Match Scope

Distinguish logical architecture, deployment topology, data flow, and network/security diagrams. A logical diagram need not show every subnet or policy. ORR requires the right diagram type for the question being tested and clear links among them.

### Environment-Specific Reconciliation

Production may differ from staging in region, scale, identity, data classification, or network segmentation. Intentional differences must be recorded as environment-specific decisions and reviewed. Do not demand identical environments where inappropriate; prove differences do not break design and test assumptions.

## 5. Reconciling Dependencies and Interfaces

A dependency appearing in code but missing from inventory leaves a gap in ownership and incident readiness. A dependency in a diagram that is no longer used can leave excess permissions or resources behind.

Reconcile:

- Service catalog against runtime call/connection inventory.
- Dependency manifests/SBOMs against actual packages in artifacts.
- API contracts against deployed endpoints and schemas.
- Events/topics/subscriptions against consumers and owners.
- Vendor lists against outbound endpoints, accounts, and credential references.
- Timeout/retry/quota assumptions against actual configuration.
- Dependency health checks and alerts against runbooks.

### Interface Contracts

For APIs or events, check:

- Versions and compatibility policies.
- Request/response schemas.
- Required/optional fields and defaults.
- Error codes and retryability.
- Idempotency and ordering.
- Authentication/authorization.
- Timeouts, rate limits, and payload limits.
- Deprecation policies.

A dependency update may keep the same API name while altering semantics, quotas, or error behavior. Record versions and compatibility test evidence.

## 6. Reconciling Infrastructure as Code with Actual Infrastructure

IaC declares desired state, yet live resources can change outside pipelines. Drift can arise from emergency actions, console edits, external automation, policy updates, or stale state files.

### Common Sources of Drift

- Editing security groups or firewalls directly in the cloud console.
- Manually changing replica counts, autoscaling, or node pools.
- Provisioning buckets/databases/resources outside IaC.
- Altering DNS, certificates, or routes.
- Post-incident console hotfixes not backported into repositories.
- Stale IaC state or missing resource imports.
- Provider defaults changing after upgrades.
- Independently updated organizational guardrails/policies.

### Reconciliation Process

1. Pin the IaC commit and provider/module versions.
2. Generate a plan/diff from refreshed state.
3. Collect actual inventory from the target account/project/region.
4. Compare resources, properties, policies, and relationships.
5. Classify drift: expected, approved temporary, accidental, or unknown.
6. Assess blast radius and security impact.
7. Update IaC or create an exception with owner/expiry.
8. Apply through the change process and verify observed state afterward.

### Do Not Blindly Apply Plans

A plan may propose deleting or replacing resources due to stale state or intentional drift. Review destructive actions, data retention, dependencies, and maintenance windows before applying. Production changes require policy-compliant approvers.

### Drift Record

Each mismatch should record:

- Resource ID and environment.
- Expected and observed properties.
- Detection source and timestamp.
- Person/automation likely responsible for the change.
- Security, availability, and data impact.
- Remediation or rationale for keeping the difference.
- Owner, approver, and expiry if an exception.
- Post-resolution evidence.

## 7. Reconciling Environment Configuration

Configuration directly controls runtime behavior. The same image with different configs can produce systems with different endpoints, timeouts, features, permissions, capacities, and data handling.

### Configuration Groups

- Application properties and environment variables.
- Database connections, pools, and migration modes.
- Dependency endpoints, timeouts, retries, and circuit breakers.
- Queues/topics, consumer concurrency, and retention.
- Cache TTL, namespaces, and invalidation.
- Feature flags and rollout percentages.
- Authentication, authorization, and CORS.
- TLS, certificate references, and trust bundles.
- Logging, tracing, metrics, and sampling.
- Resource requests/limits, autoscaling, and quotas.
- Network policies, ingress/egress, and allowlists.
- Backup, retention, recovery, and replication.

### Shared vs. Environment-Specific Configuration

Separate:

- Safe shared defaults.
- Environment/region overlays.
- Secret references.
- Owned feature flags.
- Mutable runtime parameters.

Do not copy a production config file wholesale to staging if it contains inappropriate endpoints or permissions. Neither let each environment drift independently without a shared baseline and rationale.

### Reconciling Effective Configuration

Files in Git may not be the final configuration. Values can be overridden by environment variables, ConfigMaps, secret managers, CLI flags, admission policies, or platform defaults.

Therefore, inspect effective runtime configuration safely:

- Capture key names and versions/references without dumping secret values.
- Verify precedence and override sources.
- Compare against approved config revisions.
- Check critical settings such as endpoints, timeouts, TLS, auth, and resource limits.
- Record observation timestamp and target workload/version.

### Secrets Must Never Enter Evidence

Never screenshot or export passwords, tokens, private keys, or connection strings containing secrets. Use secret names, version IDs, rotation timestamps, and metadata references. If secret validity must be confirmed, verify within the secret manager or run controlled authentication tests.

## 8. Reconciling Artifacts with Source and Build

Artifacts are the actual deployable units: container images, packages, binaries, charts, static bundles, or deployment archives. A source revision does not by itself prove an artifact was built from that source.

### Identifiers to Link

- Repository and source commit SHA.
- Branch/tag and review status.
- Build pipeline ID/run ID.
- Builder identity and build environment.
- Dependency lockfile and toolchain versions.
- Artifact name/version.
- Immutable digest/checksum.
- Registry/repository location.
- SBOM and vulnerability scan references.
- Signatures and provenance/attestations.
- Test reports bound to the digest.

### Using Digests Instead of Mutable Tags

Tags such as `latest`, `stable`, or `release` can be repointed to different contents. Release manifests should pin images using immutable digests, for example:

~~~text
registry.example.internal/orders/api@sha256:<digest>
~~~

The digest value in the example is a placeholder. In real release records, use the digest returned and verified by the registry/build system.

### Provenance and Chain of Custody

Provenance documents which source, builder, process, and dependencies produced an artifact. Organizations can use signed build attestations or equivalent mechanisms to prove the artifact was not modified post-build.

Verify:

- Build originated from a trusted pipeline.
- Source revision was reviewed with no out-of-band modifications.
- Dependencies resolved from allowed sources.
- Artifact digest matches across build, registry, testing, and deployment.
- Signatures/attestations are valid with a trusted issuer.
- Artifact was not overwritten after approval.

### SBOM and Dependency Scans

An SBOM lists components inside an artifact. Reconcile the SBOM against dependency manifests and scan reports to catch unexpected packages, version mismatches, or vulnerable libraries. SBOMs must tie to the exact digest; an SBOM from another build does not represent the releasing artifact.

## 9. Reconciling Deployment Manifests and Runtime

Deployment manifests state deployment intent; runtime inventory shows what artifacts and configurations workloads actually received.

Verify:

- Namespace, cluster, account, region, and environment.
- Workload name, replica count, and rollout strategy.
- Image digest and package version.
- ConfigMap/config revision and secret references/versions.
- Resource requests/limits and autoscaling.
- Services, ingress, routes, and network policies.
- Service accounts, IAM roles, and permissions.
- Volumes, storage classes, and mounts.
- Health/readiness/liveness probes.
- Running, pending, or crash-looping pods/instances.
- Rollout status and instances still on old versions.

### Mixed Versions During Rollouts

During rolling deployments, multiple versions may temporarily coexist. Determine:

- Allowed duration of mixed versions.
- Backward compatibility of APIs/events/schemas.
- Which jobs or workers must upgrade in order.
- When rollout is considered complete.
- How to detect instances stuck on older versions.

Do not mark a release complete merely because the deployment controller reports success if old instances remain outside policy.

### Post-Deploy Verification

After deployment, collect runtime digests, config revisions, and rollout status. Compare with the release manifest. If the platform injects sidecars or mutates resources automatically, document allowed mutations and policy sources so benign mutations are not flagged as abnormal drift.

## 10. Checking Compatibility Across Application, Schema, and Dependencies

A release may span multiple components deployed in different sequences. Compatibility must be verified before, during, and after rollout.

### Database Migrations

- Are migrations ordered and versioned properly?
- Are there destructive changes?
- Can the old application version run against the new schema during rolling windows?
- Are there long backfills or index builds?
- Are there lock or downtime risks?
- Is rollback feasible, or is roll-forward required?
- Is there a backup/restore point before migration?

### API and Event Schemas

- Do old consumers understand new payloads?
- Do new producers emit fields old consumers cannot handle?
- Have ordering, retry, or idempotency semantics changed?
- Are version compatibility and deprecation documented?
- Are there consumer/provider contract tests?

### Runtime and Platform

- Is JDK/runtime version compatible with base image and platform?
- Do kernel, architecture, libc, or native libraries align?
- Are Helm charts/operators/CRDs at compatible versions?
- Do admission policies or service meshes alter behavior?
- Are TLS/cipher/certificate chains compatible?

### Dependency Versions

Record actual versions of managed services, SDKs, drivers, broker protocols, and APIs. Never assume a dependency remains compatible simply because its endpoint URL stayed unchanged.

## 11. Release Manifest: A Unified Description

A release manifest gathers everything needed to reproduce and verify a release. It should be generated automatically by pipelines or controlled sources, then reviewed per policy.

Useful fields:

- Release ID and service.
- Source commit and build ID.
- Artifact digest and registry.
- SBOM, signature, and provenance references.
- Config revision and secret references/versions.
- IaC revision/plan ID.
- Deployment manifest/chart version.
- Database migration/schema version.
- Dependency/API versions.
- Target environment/region.
- Test evidence and security scans.
- Change record and approvals.
- Rollout strategy and rollback reference.

### Do Not Embed Secrets in Manifests

Manifests are evidence and may be retained long-term. Include only secret names, version IDs, or access-controlled references. Never store secret values, private keys, tokens, or production data.

### Manifest Must Match Tested Artifacts

If performance/security tests ran on digest A while the release manifest points to digest B, test results do not prove B passes. Rebuild and re-run affected tests, or prove both digests represent the exact same artifact through a trusted mechanism.

## 12. Security and Policy Reconciliation

Reconciliation looks not only for config mismatches, but also whether differences violate policy.

Check:

- Image/package vulnerabilities and license policies.
- Signatures, provenance, and trusted registries.
- SBOM completeness and dependency sources.
- IAM roles, service accounts, and least privilege.
- Network exposure, ingress/egress, and security groups.
- TLS, encryption at rest, and key references.
- Secret scans and secret rotation status.
- Audit logging, retention, and access.
- Runtime security policies/admission controls.
- Data residency, classification, and privacy settings.

### Policy Violations vs. Approved Deviations

A difference may be approved for special requirements, but approval must specify scope, reason, risk owner, compensating controls, and expiry/review date. Do not turn exceptions into default baselines.

### Inspecting Sensitive Configurations

Never print all environment variables or secret-bearing manifests to CI logs. Use policy checks validating keys/values against allowlists or metadata; redact evidence before sharing.

## 13. Classifying Mismatches and Handling Drift

Not every difference is a defect. Classify mismatches to handle them properly.

| Mismatch Type | Example | Action |
|---|---|---|
| Approved difference | Production has larger replicas/capacity than staging by design | Link approval and verify exact scope |
| Expected runtime mutation | Platform injects sidecar or default labels | Confirm mutation policy and observed state |
| Temporary emergency change | Firewall rule opened during an incident | Record expiry, owner, and standardization plan |
| Unintended drift | Security group widened outside IaC | Assess impact, remediate, and audit |
| Artifact mismatch | Runtime digest differs from release manifest | Halt rollout or verify provenance before continuing |
| Config mismatch | Timeout/endpoint differs from baseline | Identify override source and fix/approve |
| Architecture mismatch | New dependency missing from diagrams/inventory | Update design after review or remove change |
| Evidence gap | Missing scan/test report bound to digest | Supply evidence or block release |

### Mismatch Handling Workflow

1. Record the mismatch with expected and observed values.
2. Identify detection source and timestamp.
3. Assess security, availability, data, and compliance impact.
4. Assign an accountable owner.
5. Decide whether to fix, retain intentionally, or block release.
6. If retaining a difference, create an exception with approver and expiry.
7. Update authoritative sources if design changed.
8. Re-verify observed state and store closure evidence.

### When to Block?

Typical blocking mismatches:

- Artifact digest mismatches the tested/approved artifact.
- Runtime runs an image or package of unknown origin.
- Secrets/identities/permissions belong to the wrong environment or are over-privileged.
- Unapproved public exposure or network path outside design.
- Schema migration risks data loss or incompatibility.
- Missing mandatory security evidence.
- Drift impacts backups, replication, monitoring, or recovery.
- Unable to identify owner or source of truth for a critical component.

Authorized roles may accept certain risks per policy, but no mismatch may be silently ignored without documentation.

## 14. Pre-Release Reconciliation Process

### Step 1: Lock the Release Candidate

- Select source revision and build.
- Assign release ID.
- Freeze changes outside the release.
- Pin artifact digest.
- Lock config, IaC, manifest, and schema revisions.

### Step 2: Gather Approved Baselines

- Architecture/ADR revision.
- Dependency inventory.
- IaC baseline and plan.
- Config schema/overlays.
- Security policies and compliance requirements.
- Compatibility matrix.

### Step 3: Gather Declared and Observed State

- Render manifests for the exact target environment.
- Capture IaC plan and actual inventory.
- Capture runtime workloads/digests.
- Verify effective config metadata.
- Check secret references and identities.
- Capture database schema/migration state.

### Step 4: Compare

- Architecture vs. actual topology and dependencies.
- IaC vs. cloud/cluster resources.
- Config baseline vs. effective config.
- Release manifest vs. registry and runtime digests.
- SBOM vs. dependency manifests.
- Schema migrations vs. application compatibility.
- Security policies vs. observed permissions/exposure.

### Step 5: Classify and Handle Mismatches

- Fix source/manifest/config/IaC if wrong.
- Re-review architecture if design changed.
- Create exceptions if differences are accepted.
- Block release if mismatches are severe or evidence is missing.

### Step 6: Re-Verify After Fixes

- Rebuild if source or dependencies changed.
- Generate new digest and update manifest.
- Re-run affected tests/scans.
- Re-render IaC plans/configs.
- Verify observed state.

### Step 7: Package Release Evidence

- Bind all reports to release ID and artifact digest.
- Record owner, reviewer, approver, and timestamps.
- Store mismatches/exceptions and statuses.
- Issue go/no-go recommendation to ORR.

## 15. Post-Deploy Verification and Continuous Reconciliation

Reconciliation does not end upon release approval. Post-deploy, observed state must be compared against manifests and baselines to catch rollout failures or new drift.

### Post-Deploy Checks

- Runtime digest matches manifest.
- Config revision/effective config matches approved version.
- Replica counts, resource limits, and topology meet targets.
- Dependency connections and endpoints are accurate.
- Schema migrations finished.
- Health/readiness probes and synthetic transactions pass.
- SLIs/SLOs, latency, errors, and saturation stay within thresholds.
- Alerts, dashboards, tracing, and logs work.
- Backups/replication and recovery controls remain unaffected.
- No pods/instances remain on old versions outside rollout policy.

### Continuous Drift Detection

Scheduled or event-driven checks can run for:

- Cloud configuration drift.
- Kubernetes manifest/runtime drift.
- IAM policy and permission drift.
- DNS/network/certificate drift.
- Secret reference/version drift.
- Artifact/image drift.
- Feature flag and runtime parameter drift.

Drift detection needs valid suppressions/exceptions, owners, and alert routes. Do not page on harmless metadata changes; classify by impact and policy.

## 16. Ownership, Review, and Approval

Reconciliation involves multiple roles, yet each part must have an ultimate accountable owner.

| Role | Responsibility |
|---|---|
| Service owner | Confirms release scope, service behavior, and overall readiness |
| Architect/technical lead | Confirms architecture, ADRs, dependencies, and interfaces |
| Release/build owner | Confirms source, pipeline, artifact digest, and provenance |
| Platform/infrastructure owner | Confirms IaC, topology, network, runtime, and observed state |
| Application/config owner | Confirms config revisions, feature flags, and effective values |
| Database/data owner | Confirms schema, migrations, backups, and data compatibility |
| Security owner | Confirms SBOM, scans, signatures, IAM, secrets, and policies |
| Operations/on-call | Confirms dashboards, alerts, runbooks, and post-deploy checks |
| Change approver | Approves release/change within authority |
| Risk/business owner | Accepts residual risk and business impact |

### Review Principles

- Change authors should not self-approve critical changes if policy mandates separation of duties.
- Reviewers need access to underlying evidence, not just summaries.
- Approvals must bind to specific revisions/digests.
- If artifacts or configs change after approval, re-evaluate approval scope.
- Exceptions must have expiries and owners.

## 17. Evidence Management and Traceability

Evidence should be stored by release ID with appropriate permissions and retention. Reviewers must be able to navigate from any decision back to evidence sources and vice versa.

### Evidence Index

An index should contain:

- Release ID and service.
- Source commit, build ID, and artifact digest.
- Architecture/ADR revision.
- IaC commit/plan and drift report.
- Config revision and secret metadata references.
- SBOM, scans, signatures, and provenance.
- Schema/migration version and compatibility report.
- Test run IDs and test reports.
- Deployment record and runtime inventory.
- Mismatch/exception register.
- Approval and go/no-go records.

### Integrity and Retention

- Store reports in access-controlled systems.
- Protect logs/evidence from unauthorized modification.
- Record timestamps and creators.
- Keep hashes/checksums if file integrity needs checking.
- Avoid storing secrets or unnecessary PII.
- Retain per policy, contracts, and legal obligations.
- Link evidence rather than copying sensitive data across multiple places.

### Evidence Freshness

Evidence can become invalid when source, config, artifact, or target changes. Record collection timestamps and invalidation conditions. For example, a runtime inventory captured before a hotfix does not prove post-hotfix state.

## 18. Sample Release Manifest

The template below illustrates identifiers to link. Bracketed values are placeholders.

~~~yaml
release_manifest:
  release_id: "REL-2026-042"
  service: "order-api"
  target:
    environment: "production"
    region: "[region]"
    cluster: "[cluster reference]"
    namespace: "[namespace]"
  source:
    repository: "[repository reference]"
    commit_sha: "[immutable commit]"
    reviewed_change: "[pull request/change reference]"
  build:
    pipeline_id: "[build run ID]"
    builder_identity: "[trusted builder]"
    toolchain: "[runtime/build tool versions]"
  artifact:
    name: "order-api"
    version: "[release version]"
    registry: "[registry reference]"
    digest: "sha256:[artifact digest]"
    signature: "[signature/attestation reference]"
    provenance: "[provenance reference]"
    sbom: "[sbom reference]"
  configuration:
    revision: "[config commit]"
    environment_overlay: "[overlay reference]"
    secret_references:
      - name: "orders-db-credential"
        version: "[secret version reference]"
  infrastructure:
    iac_revision: "[iac commit]"
    plan_id: "[reviewed plan]"
    deployment_manifest: "[manifest/chart version]"
  data:
    schema_version: "[schema version]"
    migrations: "[migration set reference]"
  evidence:
    test_run: "[test run ID]"
    security_scan: "[scan report]"
    drift_report: "[reconciliation report]"
  change:
    record: "[change ID]"
    approver: "[approver reference]"
    status: "pending"
~~~

## 19. Sample Mismatch and Drift Record

~~~yaml
release_mismatch:
  id: "DRIFT-2026-017"
  release_id: "REL-2026-042"
  resource:
    type: "kubernetes-deployment"
    name: "order-api"
    environment: "production"
  comparison:
    source_of_truth: "[approved manifest reference]"
    expected: "registry/order-api@sha256:[approved digest]"
    observed: "registry/order-api@sha256:[runtime digest]"
  classification: "artifact-mismatch"
  impact:
    security: "[assessment]"
    availability: "[assessment]"
    data: "[assessment]"
  decision:
    action: "block-rollout"
    owner: "[accountable owner]"
    approver: "[decision authority]"
    exception_expiry: null
  remediation:
    change_reference: "[change ID]"
    verification_evidence: "[post-fix report]"
    status: "open"
~~~

Never put secret values into mismatch records. Store expected/observed values only if non-sensitive; for security configurations, use redacted references and controlled evidence storage.

## 20. Example: Detecting That Production Image Differs from Tested Image

The pipeline builds `order-api` from a reviewed commit, creates an image, and runs functional, performance, and security tests. Test reports record artifact digest A. The release manifest is also created with digest A.

During production deployment, the manifest gets edited to use the `stable` tag. That tag was updated after testing and now points to digest B. The deployment controller reports rollout success, yet runtime inventory reveals pods running digest B.

**Reconciliation:** The release owner compares source/build records, test reports, manifest, and runtime digest. Results show test evidence applies only to digest A; digest B has not been tested. This is an artifact mismatch; deployment success cannot be treated as release verification.

**Resolution:** The team halts rollout expansion, verifies digest B's origin and why the tag moved. If B is outside the release candidate, roll workloads back to approved digest A or cut a new release candidate from B, re-run affected tests/scans, and update the manifest. Do not edit old reports to swap digests.

**Verification:** Runtime inventory is re-read after deployment. All in-scope instances run the approved digest; config revisions, migrations, and deployment statuses are also reconciled. The evidence index links build, digest, test reports, change, and post-deploy verification.

This example shows image tags are mutable and deployment controller success does not prove the right artifact ran. Digests must be preserved end-to-end across build, test, approval, and runtime.

## 21. Example: Production Config Diverges from Reviewed Baseline

A release changes timeout and retry policies for a payment provider. The config repository specifies a 2-second timeout and up to two retries with backoff. However, effective runtime configuration in production shows a 10-second timeout and unlimited retries due to environment variables injected by a legacy secret/config platform.

**Reconciliation:** The team checks config revision, deployment manifest, environment variable sources, and effective runtime metadata. No secret values are exported; only keys, override sources, and versions are identified.

**Assessment:** Long timeouts hold connections longer, and unlimited retries can amplify load when the provider degrades. This is a mismatch affecting performance and resilience.

**Resolution:** The application/config owner identifies precedence, fixes the override source, and updates the baseline. The change is reviewed; payment timeout, retry/idempotency, and load tests are re-run against the corresponding configuration. If temporary configuration must be kept, an exception with owner, guardrails, and expiry is required.

**Verification:** Effective config is rechecked at runtime, not just read from Git files. Dashboards monitor timeouts, retry counts, connection pools, and provider errors after deployment.

## 22. Evidence Required in Operational Readiness Review

ORR must verify that the system about to release matches reviewed/tested architecture, configuration, and artifacts, and that all differences have owners and decisions.

| Topic | Evidence to Inspect | Review Question |
|---|---|---|
| Architecture baseline | Diagrams, ADR revisions, and service boundaries | Which baseline was approved? |
| Dependencies/topology | Dependency inventory, data flows, and runtime topology | Are there components or connections outside design? |
| IaC | Commits, plans, provider versions, and drift reports | Does declared infra match observed state? |
| Configuration | Config revisions, overlays, and effective config metadata | Do runtime values match the baseline? |
| Secrets/identity | Secret references/versions, IAM roles, and access reviews | Are secrets scoped to the right environment with least privilege? |
| Source/build | Commit SHA, review records, and pipeline IDs | Was the artifact built from approved source? |
| Artifact | Digest, registry, signature, and provenance | Is the tested artifact the exact artifact about to run? |
| SBOM/security | Digest-bound SBOM, scans, and policy results | Have components and security risks been checked? |
| Schema/dependency compatibility | Migration sets, contract tests, and compatibility matrix | Can versions coexist during rollout? |
| Deployment/runtime | Manifests, rollout status, and runtime inventory | Does runtime match the release manifest? |
| Mismatches/exceptions | Drift register, owner, approver, and expiry | Have differences been resolved or accepted under authority? |
| Post-deploy | Runtime digests/configs, health, SLIs, and alerts | Is post-deployment state verified? |
| Evidence integrity | Evidence index, access control, and timestamps | Is evidence traceable and trustworthy? |
| Approvals | Change records and release decisions | Do approvals bind to exact revisions/digests? |

### Minimum Readiness Criteria

Before a release is approved, prove:

- Specific architecture/ADR baseline and owner exist.
- Dependencies, trust boundaries, and topology are reconciled with target.
- IaC plans and observed infrastructure have no unexplained drift.
- Effective configuration matches baseline; secrets are referenced safely only.
- Source revision, build ID, and artifact digest link cleanly.
- Tested, scanned, signed, and approved artifact is the one deployed.
- SBOM, provenance, and security evidence bind to the exact digest.
- Schema migrations and dependency versions are rollout-compatible.
- Runtime inventory and post-deploy verification confirm exact artifact/config.
- Mismatches carry severity, owner, action, and approval/expiry.
- Evidence index traces back to originating sources.
- Change approval binds to the specific release candidate.

If you cannot prove the production artifact matches the tested artifact, or cannot determine effective configuration, there is insufficient basis to release. Record the mismatch and resolve it before proceeding.

## 23. Common Mistakes

**Treating architecture diagrams as runtime state.** Diagrams may be stale or show only a logical view. Reconcile against IaC and observed inventory.

**Reading only config files in Git.** Runtime can be overridden by environment variables, secret platforms, or admission policies. Safely check effective configuration.

**Using tags instead of digests.** Tags can point to different content after testing. Pin immutable digests in release manifests.

**Using an SBOM from another build.** That SBOM does not represent the new artifact. Bind SBOMs and scans to the exact digest.

**Treating a green IaC plan as zero drift.** State can be stale or resources can exist out of scope. Refresh state and reconcile cloud/runtime inventory.

**Auto-applying drift without review.** Plans might delete or replace critical resources. Review destructive changes and data impact.

**Ignoring mixed-version compatibility.** Rolling deployments run multiple versions simultaneously. Check API, event, and schema compatibility.

**Overlooking secrets and identities.** Right endpoints with the wrong role or secret version still cause outages or security issues. Check references, permissions, and rotation.

**Treating deployment success as release success.** Controllers can complete rollouts while runtime digests/configs are wrong or SLIs fail. Perform post-deploy verification.

**Accepting drift without expiry.** Emergency changes can turn into permanent configuration. Record owner, approver, and expiration date.

**Unbound approvals.** Approval for release candidate A does not automatically carry over to B. Bind approvals to digest/config revisions.

**Storing evidence with secrets.** Reports or screenshots can leak credentials. Redact and use controlled references.

## 24. Review Completion Checklist

Before ORR confirms the release dossier is complete, verify:

- Architecture/ADR baseline has revision and approval.
- Dependency inventory, data flows, and trust boundaries match target.
- IaC revisions/plans are reviewed and drift is classified.
- Observed infrastructure matches account, region, cluster, and network policies.
- Config revisions, environment overlays, and effective runtime configs are reconciled.
- Secrets are referenced by metadata only, never raw values.
- Source commit, build ID, builder, and artifact digest link cleanly.
- Artifact digests agree across testing, manifests, registry, and runtime.
- SBOM, signatures, provenance, and scans bind to the exact artifact.
- Schema migrations, API/event contracts, and dependency versions are compatible.
- Deployment manifests, rollout, and mixed-version windows are defined.
- Mismatches/exceptions carry impact, owner, approver, and expiry.
- Post-deploy checks verify runtime, config, SLIs, and alerts.
- Evidence index has timestamps, access control, and retention.
- Change/release approvals apply to the exact release candidate.
- All blockers are resolved or have authorized go/no-go decisions.

Reconciling architecture, configuration, and artifacts helps teams confirm the release candidate truly matches what was designed, tested, and approved. When source revisions, artifact digests, effective configurations, infrastructure, and runtime are linked in one dossier, mismatches are caught before causing production impact. A trustworthy release decision relies on version-accurate evidence, observed state, clear ownership, and every discrepancy explained or addressed under proper authority.
