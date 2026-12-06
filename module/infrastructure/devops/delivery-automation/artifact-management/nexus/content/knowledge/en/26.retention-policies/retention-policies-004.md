# Assessing Impact on Releases, Snapshots, and Dependencies Still in Use

> **Chapter:** Retention Policies  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across build and release pipelines. Topics include hosted/proxy/group repositories, Maven, npm, Docker registry, retention, access control, CI/CD, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Distinguish releases, snapshots, proxy caches, and auxiliary artifacts by usage lifecycle.
2. Evaluate the impact of a retention policy on active builds, deployed releases, rollbacks, and reproducibility.
3. Identify dependencies still referenced before deleting artifacts.
4. Design distinct retention strategies for hosted, proxy, group repositories, and different formats.
5. Distinguish component/asset deletion from blob store space reclamation.
6. Execute controlled dry runs, reviews, backups, and cleanups.
7. Handle missing package metadata, manifests, checksums, or transitive dependencies after cleanup.

## 1. Retention Is an Artifact Lifecycle Decision

A retention policy determines which artifacts must be retained, for how long, under what conditions, and who is permitted to remove them. The goal is not merely reducing storage usage. A sound policy must balance:

- **Reproducibility:** can older builds still fetch the exact dependencies they used?
- **Rollback:** are artifacts still available for the running version or permitted rollback versions?
- **Compliance and audit:** are releases, signing evidence, SBOMs, and approval records kept long enough?
- **Cost:** do blob stores, backups, and administrative effort stay within budget?
- **Security:** how are vulnerable, revoked, or prohibited artifacts handled?
- **Availability:** does cleanup disrupt builds, deployments, or consumers actively downloading packages?

Do not base retention solely on file age or large size. A brand-new artifact may no longer be needed; a very old artifact may still be a mandatory dependency to reproduce a supported release.

## 2. Classifying Artifacts Before Setting Policies

First, classify by role and how consumers reference them:

| Type | Examples | Risk Upon Deletion |
| --- | --- | --- |
| Stable release | Maven release, npm version, NuGet package, wheel, Go module version | Cannot rebuild, install, or roll back old releases |
| Snapshot/CI build | Maven SNAPSHOT, nightly build, preview package | Loss of test builds or inputs for active branches |
| Proxy cache | Artifacts fetched from Maven Central, npm registry, upstream PyPI | Must re-fetch from upstream; upstream may be unavailable or content removed |
| Container image | OCI manifest, layers, tag/digest | Deployment/rollback fails if manifests or layers are gone |
| Raw bundle | Agent installer, firmware, deployment archive | Consumers using URL paths can no longer download |
| Release evidence | SBOM, signature, provenance, checksum, manifest | Loss of origin verification and artifact auditing |
| Metadata/index | Package metadata, version index, release manifest | Clients may fail to discover or resolve assets |

Do not lump everything into a single "delete after 90 days" rule. Stable releases, snapshots, proxy caches, and evidence serve different purposes and require separate retention classes.

## 3. Releases, Snapshots, and Temporary Builds

### 3.1. Stable Releases

Stable releases have versions pinned by consumers or running in production. Delete them only when product policies, support contracts, and dependency impact analyses permit.

Information to determine before deleting:
- Which versions remain deployed in production/staging or customer environments?
- Which releases fall within the rollback window or LTS/support window?
- Are artifacts needed for forensics, audits, rebuilds, or compliance?
- Do verified, restorable backups/replicas exist?
- Do consumers pin by coordinate/version or image digest?

For immutable releases, content under the same version is generally never overwritten. If a release is revoked due to a security issue, prefer marking it revoked/quarantined and blocking promotion/downloads via process; deletion decisions must weigh investigation needs and remaining old consumer references.

### 3.2. Snapshots and Nightly Builds

Snapshots are updated periodically and carry no stability guarantees like releases. Recent snapshots can be kept by count or age, while avoiding deleting snapshots used by pipelines as inputs for downstream builds.

Example policies:

| Snapshot Group | Illustrative Policy | Additional Conditions |
| --- | --- | --- |
| Pull request preview | Keep 7–14 days | No release/deployment pins the preview |
| Nightly integration | Keep 30 days or 20 latest builds | Keep builds tied to incidents/release candidates |
| Branch snapshot | Keep for branch lifetime | Do not delete while the branch is supported |
| Release candidate | Keep for release window plus review period | Owner confirms final outcome |

These are design examples, not Nexus defaults. Choose timeframes according to release velocity, QA policy, and organizational investigation needs.

### 3.3. Temporary CI Artifacts

Build logs, test reports, temporary internal packages, and benchmark artifacts may have short lifecycles. However, if a CI artifact serves as release evidence or promotion input, move/store it into a release evidence store with an owner-governed rule instead of letting a generic cleanup rule delete it.

## 4. Dependencies Still in Use: The Most Critical Condition

An artifact not downloaded for several months is not necessarily unused. Consumers may have cached the dependency, run long-lived deployments, or only roll back during incidents.

Active dependencies can be identified via:

1. Release manifests or SBOMs of deployed applications.
2. Lockfiles and dependency graphs of still-supported source branches.
3. Pipeline build manifests within the retention period.
4. Deployment inventory: currently running versions/container digests.
5. Release/rollback catalogs and lists of supported versions.
6. Consumer access logs and download history, when available.
7. Format-specific package metadata or dependency metadata relationships.

**Recent downloads are not the sole proof of active use.** A production artifact may go un-downloaded for long periods because nodes cached it, yet it must still be kept for rollback or scale-out.

### 4.1. Reverse Dependency Impact

Before deleting a library/package, ask which applications or releases depend on it. This is the reverse dependency problem: given an artifact slated for deletion, find consumers with direct or transitive dependencies on it.

Example:

~~~text
checkout-service:5.4.0
  └── platform-bom:3.2.0
       └── auth-client:2.1.7

admin-portal:8.6.0
  └── auth-client:2.1.7
~~~

Deleting `auth-client:2.1.7` may render both releases unable to reconstruct their dependency graphs, even if the artifact has not been downloaded recently.

Nexus Search API can help find stored components/assets; Search API itself does not automatically provide a complete dependency graph for every format. Dependency inventories usually must come from SBOMs, lockfiles, POM/package metadata, build manifests, or external catalog systems.

### 4.2. Creating a Dependency Impact Report

Before cleanup, compile a table:

| Artifact Planned for Deletion | Referencing Consumer | Environment/Version | Owner | Decision |
| --- | --- | --- | --- | --- |
| `auth-client:2.1.7` | checkout-service | Production 5.4.0 | Payments | Retain |
| `auth-client:2.1.7` | admin-portal | Production 8.6.0 | Platform | Retain |
| `preview-ui:0.9.0-rc.3` | Expired preview job | No longer deployed | Web team | Safe to delete after review |

Where the owner is unknown or dependencies cannot be determined, the status should be **unknown / hold**, not automatically marked eligible for deletion.

## 5. How Does Repository Type Affect Retention?

| Repository Type | Contents | Retention Approach |
| --- | --- | --- |
| Hosted | Artifacts published and owned by the organization | Based on release policy, support window, rollback, audit, and dependency reachability |
| Proxy | Cached artifacts from upstream | Based on cache policy, capacity, upstream availability, and build/reproducibility needs |
| Group | Aggregated hosted/proxy endpoint | Do not treat a group as an independent data store; evaluate the member repositories actually storing artifacts |

A group repository generally does not store separate copies of member components. Cleanup must target the exact hosted/proxy members holding the assets. Do not run cleanup on a group as if the group were its own blob store.

### 5.1. Hosted Retention

Hosted repositories are the source of truth for internal artifacts. Distinguish between:
- Supported stable releases.
- Snapshots or nightly builds.
- Unpromoted candidates/staging.
- Revoked/quarantined artifacts.
- Release-attached evidence and metadata.

Separate hosted repositories can be created per lifecycle to simplify policies, e.g., snapshots separated from releases. Evaluate impacts on client URLs, group memberships, and permissions before migrating.

### 5.2. Proxy Cache Retention

Proxy caches serve speed and resilience when upstream is slow or temporarily unavailable. Clearing cache may force subsequent requests to re-fetch from upstream.

Before reducing cache:
- Determine whether upstream guarantees retaining that version.
- Check upstream licenses/terms and caching rules.
- Evaluate offline build or disaster recovery needs.
- Review download frequency and cache size.
- Do not delete cache actively downloaded by consumers or serving critical builds.

Cache eviction is not equivalent to revoking an internal release. Do not apply the same retention target to hosted releases and proxy caches.

## 6. Cleanup Policies and Blob Store Compaction Are Two Different Things

In Nexus, distinguish two phases:

| Activity | Effect | Result |
| --- | --- | --- |
| Cleanup policy/task | Selects components/assets matching criteria and marks/deletes content per Nexus mechanism | Artifacts/components removed from repository per task behavior |
| Compact blob store | Reclaims physical space from blob store after content is deleted/unreferenced per storage mechanism | Space can be returned to filesystem/object storage |

Running cleanup does not necessarily reduce filesystem usage immediately. Conversely, compact blob store is not a tool for choosing which artifacts to delete; it processes storage after appropriate deletions/cleanups.

Exact ordering and task names depend on Nexus version/blob store type. Consult documentation for your exact version and do not run compaction as a substitute for cleanup policies.

### 6.1. Cleanup Policies Are Not Backups

Cleanup is an action that removes data per policy. Backups create recoverable copies. If a policy selects the wrong release, cleanup and compaction can make recovery harder or impossible without backups.

Before applying destructive rules:
- Verify scheduled backups and restore tests.
- Capture dry run/preview results if supported by the version.
- Save the list of assets/components expected to be affected.
- Have a reviewer for release/evidence repositories.
- Run at a small scope first.

## 7. Designing Retention Policies by Conditions

A policy must be described using clear conditions, avoiding vague statements like "delete old packages."

| Attribute | Example |
| --- | --- |
| Repository scope | `maven-snapshots`, `npm-preview`, `docker-ci` |
| Component/asset scope | Snapshots/prereleases or format-specific packages |
| Age/last downloaded | Greater than selected number of days |
| Component count | Retain N latest versions per component |
| Tag/version pattern | Snapshot, preview, nightly, or release channel |
| Exclusion | Versions pinned by release manifests/rollback catalogs |
| Owner/approval | Responsible team and exception approver |
| Review period | Policy re-evaluation date |

Not every cleanup policy condition exists for every format or Nexus edition. Parameters like last downloaded, component age, asset age, tag/version pattern, and component count must be verified in your instance's UI/tasks.

### 7.1. Using Age and Count Together

Example: retain the 20 latest snapshots and do not delete snapshots under 14 days old. How conditions combine depends on cleanup task semantics: conditions may be joined by AND/OR or applied by different selectors/actions. Read the rule description in the UI/documentation and test on lab datasets to confirm exact result sets.

Do not assume "retain 20" means retaining the 20 newest items across the entire repository; scope may be per component or per selector. Test using components with multiple versions in a dry run.

### 7.2. Exclusions and Allowlists

Long-term supported releases, deployed versions, rollback artifacts, or release evidence may require exclusions/allowlists. However, allowlists should not rely on user-assigned filenames if those names can be altered.

Manage exceptions via manifests/catalogs with owners and expiration dates; review expired exceptions to avoid retaining artifacts indefinitely without justification.

## 8. Differences by Format

Format-specific retention requires understanding deletion units and metadata relationships:

| Format | Considerations | Risk of Incomplete Deletion |
| --- | --- | --- |
| Maven | Component has POM, JAR, classifiers, and checksums | Missing assets cause resolution or build failures |
| npm | Package name/version, tarball, and package metadata | Metadata remains while tarball is lost or vice versa |
| Docker/OCI | Tag, manifest, config, and shared layers | Tag/manifest references missing layer; deployment/rollback fails |
| NuGet | Package ID/version, `.nupkg`, and metadata/feed | Restoring older versions fails |
| PyPI | Project/version, wheel, and sdist | Loss of platform binaries or source distributions |
| Go | Module path/version, `.info`, `.mod`, `.zip`, and checksum behavior | Module download or version listing fails |
| Raw | File path, manifest, checksum, signature, and consumer URLs | Fixed URLs or release manifests point to deleted files |

For Docker/OCI, layers can be shared across multiple manifests. Blob reclamation must rely on Nexus-supported reference/garbage collection mechanisms; never delete layer files directly from the filesystem.

For Maven/npm/NuGet/PyPI/Go, evaluate components/versions and all associated assets per format semantics. Never manipulate blob files directly to implement retention.

## 9. Metadata, Indexes, and Caches After Cleanup

Package managers typically require metadata to discover versions and download assets. After cleanup, verify:

- Components/versions no longer appear downloadable if assets were deleted.
- Search API and UI reflect the desired state once the task finishes.
- Group members no longer serve invalid content to consumers.
- Package metadata/indexes/caches are updated per format and repository mechanisms.
- Client caches do not produce misleading test results.

Do not edit metadata/indexes directly in the blob store. Use Nexus-supported cleanups/tasks/APIs and verify with real clients.

## 10. Cleanup Evaluation and Execution Workflow

Apply a controlled cycle:

~~~mermaid
flowchart TD
    A["Propose retention rule"] --> B["Finalize scope/repository/format"]
    B --> C["Inventory candidate artifacts"]
    C --> D["Dependency + release impact analysis"]
    D --> E{"Any consumer/rollback/audit dependencies?"}
    E -->|Yes or unknown| F["Exclude / Hold / request owner review"]
    E -->|No| G["Dry run / preview results"]
    G --> H["Review list and backup/restore readiness"]
    H --> I{"Approved?"}
    I -->|No| J["Adjust policy"]
    J --> A
    I -->|Yes| K["Run cleanup in maintenance window"]
    K --> L["Verify consumers and repository state"]
    L --> M["Compact blob store per guidance"]
    M --> N["Record audit and review policy"]
~~~

### 10.1. Detailed Steps

1. **Scope:** record Nexus instance, repository, format, and artifact types.
2. **Inventory:** gather candidate list, versions, last download if available, sizes, checksums, and owners.
3. **Dependency graph:** cross-reference SBOMs, lockfiles, release manifests, deployment inventories, and rollback catalogs.
4. **Exclusion:** place supported releases or items with undetermined dependencies on hold.
5. **Dry run:** generate the concrete list to be affected; do not rely solely on reading rule expressions.
6. **Approval:** repository owner, service owner, and storage/security owner review based on impact level.
7. **Backup readiness:** verify appropriate backups and restore procedures.
8. **Execution:** run cleanup on a small scope, during off-peak hours, with active monitoring.
9. **Verification:** test resolving/downloading retained versions, and confirm targeted versions are no longer served.
10. **Compaction:** execute in the order/tasks supported by Sonatype for your storage type.
11. **Audit:** log policy version, task run, actor, candidate count, reclaimed bytes, and exceptions.

### 10.2. Never Run Directly on Production Without Preview

In lab, create fixtures containing old releases, new releases, snapshots, multi-asset packages, and artifacts pinned by a test consumer. Inspect what the rule selects before promoting to production.

If your Nexus version lacks preview/dry-run for the criteria used, build an independent candidate report using Search API/inventory and review manually. This report only aids decision-making; it does not replace the actual semantics of the cleanup engine. Minimize the time gap between inventory and execution since repositories can change.

## 11. Release Reproducibility and Rollback

Retention must be evaluated alongside release support policies:

- Keep all dependencies needed for supported or LTS releases per commitments.
- Keep container images by the digests running in deployment inventories.
- Keep release evidence for the corresponding audit retention period.
- Keep artifacts and dependencies during the rollback window after deploying a new version.
- Keep the last release before major migrations if data or service rollback may be required.
- For dependencies from proxies, consider caching/hosting critical dependencies internally if upstream does not guarantee longevity and policy allows.

### 11.1. Rebuilding Does Not Necessarily Equal Rollback

Rebuilding from source at the same tag when upstream dependencies have changed, been deleted, or become unreachable can produce different output or fail to build. Keeping release binary artifacts enables exact rollback; keeping source and lockfiles supports reproducibility; keeping provenance/SBOM supports proving inputs.

Therefore, distinguish:

| Goal | What to Keep |
| --- | --- |
| Redeploy exact approved binary | Release artifact and digest |
| Rebuild from source | Source revision, toolchain, dependencies, and build recipe |
| Production rollback | Supported artifacts/container digests and deployment configurations |
| Audit/compliance | Artifacts, signatures, provenance, SBOMs, approval records |

Keeping only the JAR/container while deleting all evidence can weaken auditability; keeping only source while deleting dependencies may prevent rebuilding.

## 12. Security, Quarantine, and Legal/Security Holds

Not every artifact slated for removal should be deleted immediately. For packages with critical vulnerabilities, license violations, or suspicious provenance:

1. Identify affected versions/digests.
2. Block new publishes/promotions/deployments per policy.
3. Quarantine or restrict access if supported by Nexus/version/workflow.
4. Preserve evidence needed for incident response, including digests, provenance, SBOMs, and upload/audit logs.
5. Identify consumers/deployments using the artifact.
6. Replace with remediated versions and update release metadata.
7. Delete per retention/legal policy only after incident owner approval.

Legal holds, investigation holds, or security holds must take precedence over normal age/count cleanups. If the cleanup engine does not understand hold metadata, use a tested external exclusion mechanism.

## 13. Monitoring Retention Effectiveness

Monitor before/after cleanup:

| Metric | Meaning |
| --- | --- |
| Candidate component/asset count | Scale of data planned for deletion |
| Excluded/held count | Artifacts retained due to dependencies or owner review |
| Cleanup task result | Success, errors, and runtime |
| Blob store logical size | Content size by repository/storage |
| Physical storage used | Actual space after compaction |
| Restore test result | Ability to recover artifacts/evidence |
| Consumer failures | Resolve/download failures after cleanup |
| Re-download from proxy | Cache miss/upstream dependency levels after eviction |
| Exceptions age | Number of exceptions overdue for review |

Do not treat reduced physical space as the sole success metric. If cleanup saves storage but breaks builds/rollbacks, the policy caused damage.

### 13.1. Task Scheduling and Execution Permissions

Cleanup tasks should have owners, schedules, scopes, notifications, and runbooks. Separate permissions for creating/editing policies, running tasks, and administering repositories by duty. Do not grant routine release pipelines permission to bulk-delete artifacts.

Test policies in a sandbox or pilot repository, recording task configuration and Nexus version. After upgrades, regression-test selectors/conditions as names, behaviors, or format support may change.

## 14. Hands-On Exercise: Retention for Maven Releases and Snapshots

**Context:** Nexus has `maven-releases`, `maven-snapshots`, and the `maven-public` group. Several production services still depend on older releases; CI snapshots are generated daily.

### Task A — Build a Dependency Inventory
1. Pick a Maven release component with multiple versions.
2. Collect POMs/dependency trees and release manifests of supported services.
3. Identify which versions appear in production, staging, or rollback catalogs.
4. Assign owners to each consumer and record referenced versions/digests.
5. Classify artifacts with undetermined dependencies as `hold`.

### Task B — Propose Retention
1. Define separate policies for `maven-releases` and `maven-snapshots`.
2. For releases, retain supported/LTS/rollback versions and audit evidence.
3. For snapshots, propose an age/count policy per branch/build lifecycle.
4. Record exclusions/allowlists and exception review dates.
5. Explain the impact when proxy cache loses an upstream dependency.

### Task C — Simulate Cleanup
1. Create a lab repository containing releases, snapshots, and multi-asset components.
2. Configure a candidate cleanup policy using chosen conditions.
3. Run preview/dry run if supported by your version; otherwise, build an independent candidate report.
4. Cross-check candidates against the dependency inventory and rollback catalog.
5. Run cleanup in lab.
6. Verify components/assets, Search API, and Maven resolution after cleanup.
7. Run blob store compaction per version guidance and compare logical/physical usage.

### Task D — Rollback Drill
1. Pick a retained release and verify downloading it through the group.
2. Restore a lab backup into an isolated test environment.
3. Confirm artifacts, metadata, and evidence are usable.
4. Record restore time and external dependencies outside Nexus still needed.

### Acceptance Record

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Repository scope | Hosted/proxy/group and format |
| Retention class | Release, snapshot, proxy cache, evidence |
| Candidate count | Components/assets expected to be impacted |
| Dependency analysis | SBOM/lockfile/POM/deployment references |
| Exclusions/holds | Versions, reasons, owners, and review dates |
| Policy semantics | Verified selector/condition and AND/OR behavior |
| Dry run | Preview/report and reviewer |
| Execution | Task ID, timestamp, actor, result |
| Storage | Logical size and physical size before/after compaction |
| Verification | Resolve/download, asset list, and checksums |
| Recovery | Backup reference and restore test result |

### Self-Assessment Questions
1. Why can retention not rely solely on artifact age?
2. How do releases and snapshots differ in lifecycle commitments?
3. Why are recent downloads not the only way to determine if an artifact is still in use?
4. What data sources does reverse dependency impact analysis require?
5. When owner or dependencies cannot be determined, how should a candidate be handled?
6. How do hosted, proxy, and group repositories differ in retention roles?
7. How do cleanup policies and blob store compaction differ?
8. Why is a group not an independent artifact store requiring its own cleanup?
9. Why can a component break if only one asset is deleted?
10. How do Docker tags, manifests, and shared layers complicate retention?
11. Why is rebuilding not always equivalent to redeploying a release binary?
12. What must be verified before and after executing production cleanup?

## 15. Key Takeaways

- **Retention must account for dependencies and rollback capability.** Artifacts not downloaded recently may still be used by production, caches, releases, or audit processes.
- Classify stable releases, snapshots/CI, proxy caches, containers, Raw bundles, and release evidence into separate policies.
- Before deleting a package, produce a reverse dependency impact report from SBOMs, lockfiles, POM/metadata, deployment inventories, release manifests, and owners.
- If consumers or owners cannot be identified, place in `hold` status; never assume such artifacts are safe to delete.
- Hosted keeps organization-owned artifacts; proxy cache can re-fetch from upstream; group is an aggregated endpoint, not an independent blob store.
- Cleanup policies select content to remove; blob store compaction reclaims physical space afterward. The two activities do not replace one another.
- Use dry runs/previews, approvals, backup/restore tests, small-scope execution, and package client verification after cleanup.
- Retain releases and evidence per support/audit windows; process security/legal holds ahead of standard cleanup.
- Measure success by storage, build/restore/rollback health, and consumer health—not just GB reclaimed.

## References

- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html)
- [Sonatype — Cleanup Tasks](https://help.sonatype.com/en/cleanup-tasks.html)
- [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html)
- [Sonatype — Search API](https://help.sonatype.com/en/search-api.html)
- [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html)
- [CycloneDX — Specification](https://cyclonedx.org/specification/)
- [SPDX — Specification](https://spdx.github.io/spdx-spec/)
