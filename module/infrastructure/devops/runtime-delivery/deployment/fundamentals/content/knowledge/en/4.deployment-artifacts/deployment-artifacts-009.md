# Version Retention Policies for Reconciliation and Rollback

When deploying a new version, operations teams need to know precisely which version is running, what the previous version was, and which artifact can be restored if a release fails. These questions can be answered reliably only when versions are clearly identified and retained under a deliberate policy. A **version retention policy** defines which artifacts and release data must be kept, for how long, where, who has deletion rights, and under what conditions revocation is allowed.

In DEVOPS_DEPLOYMENT_FUNDAMENTALS, this policy is part of safe reconciliation and rollback capability. It enables teams to reconstruct deployment history, compare releases, investigate bugs, and restore a known artifact. Deleting versions too early leaves rollback plans existing only on paper. Retaining everything indefinitely without governance inflates registry and storage costs, complicates management, and leaves artifacts containing vulnerabilities or sensitive data lying around.

## 1. What Problems Does a Version Retention Policy Solve?

Each build can produce one or more artifacts: container images, application packages, binaries, packages, charts, manifests, or packaged configuration files. Pipelines may produce numerous builds per day, while production uses only a subset of them. Without retention rules, teams struggle to know which builds remain essential and which can be purged.

A version retention policy addresses these needs:

- **Rollback:** retains the currently running version's artifact and prior versions still eligible for restoration.
- **Reconciliation:** compares the current artifact against older artifacts to pinpoint changes in code, libraries, packaging config, or dependencies.
- **Incident investigation:** recreates environments and verifies the exact artifact that caused a fault.
- **Auditing and traceability:** proves which version was built, approved, deployed to which environment, and when.
- **Compliance and support:** retains releases required by legal mandates, contracts, or product support lifecycles.
- **Cost and risk control:** removes obsolete artifacts according to clear rules while preventing accidental deletion of referenced releases.

Note that retaining artifacts is not equivalent to backing up application data. Artifacts restore software; backups and data recovery workflows handle data state. An application rollback can still fail if schemas or data changed in ways older versions cannot understand.

## 2. Identifying Versions for Accurate Reuse

Reliable retention and restoration require every artifact to carry a stable identifier. Identifiers typically combine product name, release version, build number, or content hash.

For example, a container image may be referenced by a version tag:

```text
registry.example.com/orders-api:2.3.1
```

Tags help humans recognize versions, yet tags can shift if registries allow overwriting. For strict reproducibility requirements, image digests identify content by hash:

```text
registry.example.com/orders-api@sha256:0123456789abcdef...
```

The digest above merely illustrates the reference format. Pipelines and deployment systems must capture real digests returned by registries rather than fabricating or guessing values.

Helpful identification principles include:

- Assign explicit release versions to artifacts entering live environments.
- Avoid using continually changing tags like `latest` as the sole identifier in deployment history.
- Prefer digest references when deployed content must be guaranteed unchanged.
- Enforce policies protecting critical release tags from overwriting, or audit every tag change.
- Store build metadata such as source commit, pipeline run, creation timestamp, build platform, and initiating user or workflow.
- When promoting an artifact from staging to production, reuse the exact tested artifact rather than rebuilding a separate copy whose content might differ.

Rebuilding the same commit does not guarantee identical artifacts if dependencies, base images, timestamps, or build environments shift. Comparing by source commit alone is insufficient; identify the actual deployed artifact.

## 3. What Should Be Retained Alongside a Version?

Rollback usually demands more than a single binary or container image. To understand and reconstruct a deployment, teams should link the artifact with essential components and metadata.

| Component | Role during reconciliation or rollback |
|---|---|
| Binary, package, or container image | Exact built software content |
| Manifest, chart, or deployment package | Resource declarations and version installation instructions |
| Build metadata and commit | Traces origin of artifact and pipeline run |
| SBOM and inspection results | Reveals software components inside the artifact and evaluation status at release time |
| Signatures and provenance | Verifies origin, integrity, and artifact creation process |
| Migration scripts and schema info | Assesses compatibility between application version and data |
| Release notes and test results | Explains changes, known limits, and approval evidence |
| Configuration references | Identifies environment configs applied, without storing secrets inside the artifact |

Never package secrets inside artifacts or store passwords, tokens, and private keys in release metadata. Instead, store references to configuration or secret versions compatible with the environment's management mechanism. When reconstructing a deployment, authorized principals retrieve secret values from dedicated systems.

SBOMs, signatures, and provenance must also link to the artifact's digest. If an artifact changes, evidence bound to an old digest does not attest to new content. When retaining a release, keep corresponding verification documents so they can be re-checked later.

## 4. Determining Retention Duration and Version Counts

No single retention number fits every system. Required retention depends on release velocity, defect detection latency, rollback windows, audit mandates, and artifact reproducibility.

Policies typically combine multiple conditions:

**Count-based retention:** always retain a fixed number of recent versions, such as the last 10 stable releases. This suits frequently releasing products, though fixed counts may fall short if release cadence varies.

**Time-based retention:** retain artifacts for a minimum period, such as 90 days. This helps when faults are discovered slowly or periodic reconciliations occur. However, running versions may outlive that period and still require retention.

**Usage-state retention:** always retain artifacts running in any environment, artifacts approved for release, and versions within rollback windows. This prevents purging an actively deployed artifact.

**Support or audit-based retention:** releases on long-term support branches, customer-delivered releases, or contractually regulated builds may require separate retention terms.

**Exception-based retention:** a version under incident investigation, audit review, or legal hold must be flagged with a hold status so automated cleanup never removes it.

A practical policy usually blends rules: retain all referenced artifacts, keep at least N stable releases, keep releases within defined rollback windows, and apply longer horizons to long-term support releases.

## 5. Designing Lifecycle-Driven Retention Rules

Artifacts transition through states such as newly built, tested, approved, deploying, in use, end-of-support, and eligible for deletion. Retention rules should reflect that lifecycle rather than deleting blindly by file age.

```mermaid
flowchart TD
    A[Build artifact] --> B[Verify and test]
    B --> C{Meets criteria?}
    C -- No --> X[Quarantine or delete per policy]
    C -- Yes --> D[Approved release]
    D --> E[Deploy and record reference]
    E --> F[In use / rollback window]
    F --> G{Expired and unreferenced?}
    G -- Not yet --> F
    G -- Yes --> H[Eligible for cleanup]
    H --> I[Retention check and audit]
    I --> J[Delete artifact]
```

A safe cleanup workflow should run pre-deletion checks:

1. Determine whether the artifact is referenced by any environment.
2. Check whether the artifact sits on pinned retention lists, rollback windows, or long-term support branches.
3. Verify no active legal hold, incident investigation, or audit hold applies.
4. Confirm dependent artifacts and required metadata remain preserved per policy.
5. Generate a report of objects slated for deletion and allow review for large-scale purges.
6. Delete in bounded batches, write audit logs, and abort on errors.

A key rule is never deleting an artifact merely because it is old. An old artifact running in production or serving as the last valid rollback target still requires protection. Conversely, a newly built artifact that was never approved rarely needs long-term retention unless required for investigation or auditing.

## 6. Example Version Retention Policy

Suppose `orders-api` releases multiple times per week and the team requires a 30-day rollback window. An illustrative policy might look like:

| Artifact group | Retention rule | Rationale |
|---|---|---|
| Artifacts running in any environment | Retain until no longer referenced | Never delete actively used versions |
| Stable production releases | Retain at least the last 10 versions and minimum 90 days | Supports reconciliation and late-discovered rollbacks |
| Releases inside rollback window | Retain at least 30 days after replacement | Meets committed recovery windows |
| Unpromoted pre-release build artifacts | Retain 14 days unless placed on hold | Controls registry storage consumption |
| Long-term support (LTS) releases | Retain per support duration and contract terms | Customer support and compliance |
| Artifacts flagged with critical security risk | Quarantine immediately; delete or retain evidence per security workflow | Prevents redeploying unsafe artifacts |

This is purely an example showing how counts, time windows, and status combine. Teams must calibrate durations to actual release frequency, recovery objectives, compliance obligations, and storage costs. Never copy these numbers verbatim without evaluating your own system.

Suppose version `2.3.1` is running in production, `2.3.0` was the prior release, and `2.2.8` belongs to a support branch. Even if `2.2.8` has not been deployed recently, support policies may require preserving its artifact and metadata. An age-only cleanup job could accidentally delete it; a release-state-aware cleanup job preserves the right objects.

## 7. Connecting Retention to Rollback and Data Compatibility

Rollback means reverting a service to a previous version or shifting traffic away from a new release. Doing so requires the old artifact, compatible configuration, necessary manifests, and awareness of data state. Keeping an old image while deleting migration scripts, charts, or config metadata can leave recovery incomplete.

Before deciding retention periods, answer:

- What is the maximum time between release and when the team detects a defect?
- Once detected, how long does it take to approve and execute a rollback?
- Is the old version compatible with current schemas and data?
- Can the artifact be rebuilt from source, or might external dependencies vanish or change?
- Which versions are actively used by staging, production, or self-managed customers?

If applications and schemas evolve backward-compatibly, keeping the previous artifact suffices for many rollback scenarios. If a migration dropped columns, altered formats, or transformed data irreversibly, redeploying the old binary might fail to restore functionality. In those scenarios, maintain data recovery plans, proper backups, or roll-forward strategies.

Retention periods should exceed operational rollback windows. If policy promises 30-day rollbacks while artifacts vanish after 7 days, workflows and policies contradict each other. Periodically test rollbacks to confirm artifacts, configs, access permissions, and recovery runbooks still work.

## 8. Security, Integrity, and Artifact Repository Governance

Registries and artifact repositories form part of the software supply chain. Write, read, promote, and delete permissions must be segregated by role. Build pipelines may push artifacts into staging repositories; only approved workflows should promote releases into production repositories. Cleanup tasks should receive scoped deletion rights without needing full registry administration privileges.

Safeguards to consider:

- Enable authentication and least-privilege access on registries; restrict pipeline and user identities.
- Protect critical release tags from overwriting; deploy using digests.
- Sign artifacts and verify signatures prior to deployment when workflows support it.
- Retain SBOMs, provenance, and scan results linked to corresponding digests.
- Quarantine artifacts with critical vulnerabilities or unverified origins; block them from promotion.
- Encrypt in transit and at rest; protect metadata that may contain internal details.
- Audit publish, promote, tag change, delete, and retention policy changes.
- Monitor storage usage, object counts, storage costs, and cleanup job errors.

Not every artifact discovered to have a vulnerability should be wiped immediately. If it is actively deployed or needed as forensic evidence, quarantine it from new deployment flows and follow proper handling procedures. Evidence retention must pair with restricted access and clear warning labels.

## 9. Testing and Refining Policies

A retention policy delivers value only when enforced and verified. Teams can track metrics such as:

- Artifact count and storage volume by repository, project, status, and age.
- Number of versions currently referenced by environments and within rollback windows.
- Number of artifacts retained due to exceptions, legal holds, or LTS branches.
- Number of objects eligible for cleanup, deleted objects, and deletions blocked by active references.
- Time needed to locate and redeploy a prior artifact during a rollback drill.
- Percentage of artifacts with complete metadata, signatures, SBOMs, and provenance per requirements.

Test policies in dry-run mode before enabling automated deletion. Dry-run reports must show which artifacts would be deleted and why they qualify. After cross-checking against active deployments and holds, enable cleanup in a narrow scope, observe outcomes, and gradually expand.

When adjusting retention windows, assess impacts on cost, rollback, incident investigation, and compliance. Shortening retention saves space yet jeopardizes recovery of older releases; extending retention widens the storage footprint of artifacts potentially exposed to abuse. Review policies periodically with service owners, security teams, and operations.

A sound version retention policy preserves the right artifacts for the required period, shields actively referenced versions, retains reconciliation evidence, and enables controlled cleanup. When tied to deployment history, build metadata, data compatibility, and tested rollback playbooks, teams can ship frequently while knowing precisely which versions remain recoverable and on what evidence.
