# Designing Policies by Age, Last Downloaded, and Name Pattern

## 1. Objectives and Principles

Nexus Repository stores many artifact types with different lifecycles: snapshots for daily builds, deployed releases, cached third-party packages, container images across multiple branches, and Raw files for distribution. Keeping every version indefinitely causes continuous storage growth, longer backups, and difficult artifact governance. Deleting too early breaks old build reproducibility, causes rollback failures, or strips dependencies from active consumers.

A retention policy must balance three goals:
- Retain artifacts still in use, needed for rollback, or required for audit/compliance.
- Clean up temporary, obsolete, or unreferenced artifacts using explainable rules.
- Forecast and control repository/blob store capacity with acceptable operational impact.

This lesson guides designing policies by **component age**, **last downloaded**, and **asset name pattern**, assigning policies to repositories, and operating cleanup safely in Nexus Repository.

**Scope:** Cleanup criteria, format support, component/asset evaluation, UI/API, and task behavior depend on the Nexus Repository version/edition. Name patterns and repositories are examples. Check documentation for your exact version and verify criteria in the UI before production. Do not assume all formats support the same criteria.

## 2. Distinguishing Retention Policy, Cleanup Policy, and Blob Storage

Retention is the organizational policy deciding which artifacts must be kept, for how long, and which exceptions apply. A cleanup policy translates part of those rules into criteria for Nexus to select components/assets eligible for deletion. Cleanup tasks execute the cleanup on a schedule or via supported administrative actions.

```mermaid
flowchart TD
    A["Artifact inventory and classification"] --> B["Retention rules and exceptions"]
    B --> C["Nexus cleanup policy criteria"]
    C --> D["Review scope and test candidates"]
    D --> E["Cleanup task"]
    E --> F["Components/assets removed from repository"]
    F --> G["Blob store maintenance/compaction"]
    G --> H["Monitor storage and audit"]
```

| Concept | Meaning | Example |
| --- | --- | --- |
| Retention rule | Business decision on what to keep/delete | Keep production releases for at least 12 months |
| Cleanup policy | Nexus criteria selecting eligible content | Components older than 90 days, not downloaded in 60 days |
| Blob store maintenance | Reclaiming/reusing storage after cleanup via product mechanism | Compaction per Nexus guidelines |

Removing components from a repository does not mean filesystem capacity drops immediately. The blob store may require separate maintenance/compaction tasks; exact steps depend on backend and version. Do not directly delete blob files, database records, or storage directories instead of running cleanup tasks.

## 3. Inventorying and Classifying Artifacts

Do not design retention using a single day count for every repository. First, classify by role, owner, criticality, reproducibility, and retention requirements.

| Artifact Group | Examples | Risk If Deleted Early | Initial Retention Direction |
| --- | --- | --- | --- |
| Snapshot/dev build | Maven SNAPSHOT, npm prerelease | Loss of test environments or recent builds | Keep short, clean up by age |
| CI temporary | Branch/PR builds, test images | Occupies space, low long-term value | Retain per CI lifecycle |
| Official release | JAR, npm version, installer | Loss of deploy/rollback capability | Per support and policy |
| Container image | Builds tagged by commit/release | Loss of running or rollback images | Keep deployed and rollback digests |
| Proxy cache | Third-party dependencies | Builds fail to fetch cached packages | Per cache usage and re-fetch ability |
| SBOM/provenance/signature | Release evidence | Loss of investigation/audit capability | Keep as long as or longer than artifact |
| Raw release bundle | Binaries, checksums, manifests | Loss of installers/releases | Per contract, rollback, compliance |
| Quarantined artifact | Rejected/suspicious packages | Loss of incident evidence | Per security/legal hold |

Assign an owner to each repository or path group. Artifacts without a clear owner and purpose are very difficult to evaluate during cleanup.

### 3.1. Source of Truth for Usage

An artifact may have been downloaded recently yet no longer be deployed; it may also remain deployed long-term without new downloads because nodes already cached it or do not re-pull. Last downloaded is a usage signal, not complete proof that an artifact is safe to delete.

Cross-reference against:
- Deployment inventory and running image digests.
- Release manifests, rollback plans, and supported versions.
- Build dependency graphs or lockfiles still referencing it.
- Product owner and support lifetime.
- Legal holds, audits, and security incidents.
- Pull/download history and how client caches behave.

Do not use the last downloaded field alone to delete referenced production artifacts.

## 4. Designing by Component Age

Component age is typically the elapsed time since the component was created/ingested into the repository according to Nexus metadata. Distinguish component age from asset re-upload time, source build time, or package deployment time. Verify the exact definition of the age criterion in your Nexus version.

| Repository Class | Illustrative Age Threshold | Expected Action |
| --- | ---: | --- |
| PR/branch snapshots | 14 days | Clean up older components if no hold exists |
| CI temporary artifacts | 7 days post-build | Delete per owner/job lifecycle |
| Development snapshots | 30 days | Keep a recent window |
| Proxy cache | 90 days | Clean up old content if upstream/rebuild policy allows |
| Unpromoted release candidates | 30 days | Delete if no approval/hold exists |
| Production releases | No blanket age cleanup | Retain per support/audit policy |

Thresholds are starting examples, not regulatory requirements or Nexus defaults. Actual thresholds depend on cadence, rollback duration, SLAs, storage capacity, and customer requirements.

### 4.1. When Is Age Appropriate?

Age is useful for snapshots no longer used by builds, closed PR builds, temporary post-test packages, abandoned candidates, and old caches that can be re-fetched from upstream.

Age is poorly suited as the sole condition for production releases that may need rollback, artifacts in deployment inventories, compliance evidence, packages difficult to re-fetch due to upstream retention/licensing, or deployed image digests with old tags.

### 4.2. Retaining a Number of Recent Versions

Many organizations want to keep the N most recent releases instead of relying only on days. This is a useful business rule, but do not assume cleanup criteria in every Nexus version offer a "keep last N" condition for every format. If unavailable, handle selection via supported release automation/APIs, or use repository separation and approvals.

Before deleting by age, identify deployed versions, approved rollback versions, and releases still within their support window.

## 5. Designing by Last Downloaded

Last downloaded helps identify components/assets not requested by consumers for a long time. This criterion is useful for proxy caches or repositories with many dependencies; some versions/formats expose this field in cleanup policies.

Example rules:
- Maven proxy: consider cleaning up components not downloaded in 120 days.
- npm proxy: consider cleaning up packages not downloaded in 90 days.
- Development artifacts: clean up if not downloaded in 30 days and meeting minimum age.
- Production releases: do not use last downloaded as the sole deletion condition.

### 5.1. Last Downloaded Does Not Equal Last Used

Cases where the signal is inaccurate:
- Clients use local caches and do not request Nexus.
- CI restores from runner caches or another dependency mirror.
- Container nodes keep running previously pulled images without re-pulling.
- Artifacts are deployed to offline systems or isolated environments.
- Last-download metadata does not update the way operators expect.
- Requests go through a group/proxy or different endpoint than the repository being checked.

For critical artifacts, cross-reference deployment inventories and owners before cleanup. If reliable usage data is lacking, use more conservative retention or require approval.

### 5.2. Combining Age and Last Downloaded

Using two conditions can reduce false positives, for example:
- Component older than 90 days **and**
- Not downloaded in 60 days.

Verify the logical meaning in the UI: policies may combine criteria using AND or another mechanism. Inspect the policy expression and preview/test results on your exact version.

Do not let a recent download override hard caps if retention rules require expiration, and do not use age alone when active dependencies need protection.

## 6. Designing by Asset Name Pattern

Asset names/paths often encode retention metadata such as branch, build number, version, platform, or file type. Name matchers can target artifact groups for cleanup if the format and Nexus version support this criterion.

Example naming convention:

```text
payments-api/
  snapshots/
    2.8.0-SNAPSHOT/
      payments-api-2.8.0-20261130.184500-12.jar
  ci/
    pr-1842/
      build-391/
        payments-api-pr1842.tar.gz
  releases/
    2.7.1/
      payments-api-2.7.1.tar.gz
      payments-api-2.7.1.cdx.json
      SHA256SUMS
```

Conventions can group artifacts:
- pr- or branch- for short-lived artifacts.
- SNAPSHOT for snapshots.
- build- or commit identifiers for CI outputs.
- releases/ or release versions for artifacts needing long-term retention.
- .cdx.json, .spdx.json, SHA256SUMS for release-linked evidence.

### 6.1. Regex and Name Boundaries

If the matcher uses regular expressions, write narrow patterns and test matches/non-matches. Conceptual example for CI build names:

```regex
^payments-api-ci-pr-[0-9]+-build-[0-9]+\.tar\.gz$
```

The pattern must match the exact string Nexus feeds into the matcher: asset name, path, component name, or another field. Do not assume regex applies to the full path if the UI only applies it to the filename.

| Name | Expected Result |
| --- | --- |
| payments-api-ci-pr-1842-build-391.tar.gz | Match |
| payments-api-release-2.7.1.tar.gz | No match |
| payments-api-ci-pr-1842-build-391.tar.gz.sig | No match if policy targets only tar.gz |
| other-service-ci-pr-1842-build-391.tar.gz | No match |
| payments-api-ci-pr-x-build-391.tar.gz | No match |

Pay attention to escaping dots, start/end anchors, case sensitivity, and the actual regex engine. Avoid generic `.*` patterns in multi-team repositories.

### 6.2. Naming Conventions Must Be Stable

Regex retention relies on conventions. Before deploying:
- Standardize artifact naming across teams.
- Define rules for recording versions, branches, PRs, platforms, and build IDs.
- Do not reuse release paths for temporary artifacts.
- Periodically check for assets not following conventions.
- Manage regex changes as changes capable of deleting data.

If the naming convention changes, old policies may stop matching or mistakenly match releases. Test both old and new data before enabling cleanup.

## 7. Combining the Three Criteria into a Policy

Age, last downloaded, and asset name answer different questions:
- Age: how long has the content existed?
- Last downloaded: have consumers requested the content recently?
- Name matcher: which naming group does the content belong to?

| Policy | Age | Last Downloaded | Name Matcher | Scope |
| --- | --- | --- | --- | --- |
| PR build cleanup | Over 14 days | Not required | pr-/build- | CI artifacts |
| Snapshot cleanup | Over 30 days | Not downloaded over 14 days | Can filter SNAPSHOT | Maven snapshots |
| Proxy cache cleanup | Per cache lifecycle | Not downloaded over 90 days | Unnecessary if repos are separated | Proxy repositories |
| Abandoned candidate | Over 30 days | Not required | candidate/build naming | Candidate repo |
| Production release | No blanket age | No standalone last-download | Exclude release paths | Release repositories |

The table illustrates desired logic, not official UI/AND/OR syntax. It must be mapped to criteria supported by your Nexus version. If a policy cannot express the logic accurately or lacks necessary exceptions, separate repositories or handle via controlled automation.

### 7.1. Exceptions and Holds

Before cleanup, exclude actively deployed releases, digests/versions in the rollback window, artifacts under legal/audit holds, artifacts under security incident investigation, releases still used by customers, SBOMs/signatures/provenance/manifests required alongside artifacts, and packages impossible to rebuild/re-fetch.

Nexus cleanup criteria may not automatically understand deployment inventories or legal holds. Maintain allowlists/holds in release governance and check them before cleanup.

## 8. Mapping Policies to Repositories

| Repository | Suggested Policy | Notes |
| --- | --- | --- |
| maven-snapshots | Age + last downloaded if supported | Keep snapshots still in use |
| maven-releases | Very conservative or no automated cleanup | Keep supported/rollback releases |
| npm-proxy | Last downloaded + minimum age | Verify upstream re-fetch |
| npm-hosted-releases | Retain per version/support | Do not delete published packages |
| docker-dev | Age/usage by build tag | Cross-check deployed digests |
| docker-releases | Retain deployed and rollback digests | Tags alone are insufficient to identify images |
| raw-ci | Asset name + age | Target CI/PR files only |
| raw-releases | No generic regex cleanup | Keep bundles, SBOMs, checksums |

Names are examples. Policy assignments may vary by product. Check actual repositories and ensure release repositories do not inherit snapshot policies.

### 8.1. Proxy and Hosted Carry Different Risks

Proxy caches can re-fetch dependencies from upstream, though upstream is not guaranteed to retain versions indefinitely or remain accessible. Hosted artifacts may be the sole source of internal binaries. Do not apply the same retention simply because two repositories share the same format.

For proxies, consider upstream availability, licenses, SLAs, and the impact of cache eviction during upstream outages. For hosted, check retention per support/rollback, keep approved releases and evidence, and verify delete/overwrite policies.

## 9. Configuring Cleanup Policies and Tasks in Nexus

Menu names and criteria vary by version. In the admin UI, locate Cleanup Policies and Tasks or the equivalent features per documentation.

Workflow:
1. Check version/edition and supported repository formats.
2. Check available criteria: component age, last downloaded, asset name matcher, or other criteria.
3. Create a policy with name, owner, and purpose.
4. Enter reviewed thresholds/matchers.
5. Assign the policy to the right repository in the UI.
6. Create/select a documented cleanup task.
7. Run preview/test if available; otherwise, use a sandbox repository and candidate review.
8. Execute in production only after approval.
9. Monitor task results, component/asset counts, and storage metrics.

Do not assume creating a policy runs it automatically. Verify the executing task, schedule, timezone, concurrency, and logs. Do not call undocumented internal APIs to force cleanup.

### 9.1. Preview and Dry Run

If your Nexus version offers preview/test mode, use it to inspect the candidate list before deleting. If not, create a sandbox repository with representative data or test the policy on non-critical datasets. Record the list planned for deletion and the reviewer.

Candidate review should include repository/format, component name/version, asset path/name, age/last downloaded, match reason, exceptions/holds, owner, and approval.

Policies without a candidate list or testing should not be scheduled automatically on release data.

### 9.2. Scheduling

- CI/PR artifacts can be cleaned up daily or every few days.
- Proxy caches can be cleaned up weekly/monthly.
- Release cleanup must pass review/change control if allowed by policy.
- Avoid running cleanup simultaneously with backups, restore tests, or storage migrations if recommended by product documentation.

Timing and concurrency depend on storage size, Nexus load, and operational windows. Monitor task duration and backlog.

## 10. Deleting Components, Assets, and Reclaiming Space

Cleanup deletes components/assets according to repository format semantics. Relationships between a component and multiple assets must be understood beforehand.

A Maven component may contain a POM, JAR, sources, javadoc, and checksums. For a Docker image, a manifest may reference layers/blobs shared with other images. For Raw, a path may contain a binary, SBOM, and checksum without necessarily being a component in the package-format sense.

Before enabling a policy:
- Check whether the cleanup unit is a component or an asset.
- Check if components have multiple assets/variants.
- Ensure SBOMs, signatures, checksums, and release manifests are not unintentionally separated from their subjects.
- Verify whether blobs are shared across multiple manifests/references.
- Test the specific repository format.

### 10.1. Cleanup Does Not Mean Immediate Disk Reduction

After Nexus removes metadata/content, the blob store may require compaction/reconciliation via supported tasks to reclaim/reuse storage. The exact process depends on blob store type/version. Do not delete blobs directly, run ad-hoc SQL, or clean storage directories with filesystem commands.

Monitor repository/component counts, blob store used/free space, cleanup task success/failure/duration, compaction status, filesystem volumes, and growth rates. If cleanup succeeds but disk usage has not dropped, check storage maintenance documentation instead of repeatedly running cleanup.

## 11. Protecting Releases, Rollbacks, and Active Dependencies

Release retention should be based on support duration and operational obligations:
- Keep current production versions.
- Keep one or more approved rollback versions.
- Keep releases still within their support window.
- Keep artifacts actively used by customers per contract.
- Keep SBOM/signature/provenance alongside evidence.
- Keep artifacts under legal/audit hold.
- Only clean up releases when the owner confirms no deployments/references remain.

For Docker, record deployed digests rather than just tags. For Maven/npm/NuGet, store exact versions and checksums in deployment manifests. For Raw, store full paths/hashes. This data forms a hold list that age/last downloaded cannot deduce on its own.

### 11.1. Exception Registry

You can maintain a release hold inventory outside Nexus with repository/format, coordinates/path/digest, owner/reason, release/deployment ID, start/review dates, approver, and expiration/release conditions.

Automation should check this inventory before cleanup if Nexus lacks a suitable exception mechanism. Protect the inventory and audit all changes.

## 12. Testing Policies Before Production

A representative dataset should contain new/old artifacts, recently/not-recently downloaded items, matching/non-matching filenames, releases named similarly to CI builds, multi-asset components, SBOMs/checksums/signatures, artifacts under deploy/rollback hold, and proxy packages whose upstream is unavailable.

| Test Case | Age | Last Downloaded | Name | Expected Result |
| --- | --- | --- | --- | --- |
| Old PR build | 20 days | 18 days | Matches CI | Candidate |
| New PR build | 2 days | 1 day | Matches CI | Keep |
| Old release | 400 days | 200 days | Matches release | Keep if release policy requires |
| Recently used artifact | 120 days | 2 days | Matches CI | Per approved logic |
| Different service filename | 60 days | 45 days | Non-match | Keep |
| Held release SBOM | 500 days | None | Matches sidecar | Keep per hold |
| Old proxy package | 150 days | 120 days | Any | Candidate if upstream/rebuild policy allows |

Expected outcomes are illustrative; they vary by actual AND/OR logic, criteria, and exception implementation.

### 12.1. Canary Rollout

1. Sandbox with mock data.
2. One non-critical CI repository.
3. A group of development repositories.
4. Proxy caches after checking upstream dependencies.
5. Hosted releases only with dedicated policy and owner approval.

After each step, compare candidate count, deleted file count, task duration, storage metrics, and consumer feedback. Do not expand to all repositories at once merely because a policy succeeded in sandbox.

## 13. Monitoring, Reporting, and Reviewing

Monitor total storage by blob store/repository, weekly/monthly growth rates, component/asset cleanups per policy, task failures/skipped items/durations, repositories without policies assigned, expired release holds, deleted dependencies still requested by consumers, backup sizes, and restore times.

Retention reports should explain:
- Which policy affects which repository.
- Which conditions made artifacts eligible for deletion.
- How many candidates existed and how many items were cleaned up.
- Which exceptions were retained and why.
- Observed storage reclaimed/reused.
- Who approved and when the task ran.

### 13.1. Reviewing Thresholds

Review age/last-download thresholds when release cadence, SLA/support/rollback windows, build reproducibility, upstream retention/availability, storage/backups, compliance, or Nexus version/format support change.

Do not tighten cleanup thresholds merely to solve a short-term disk shortage before checking deployed artifacts and backup/restore readiness.

## 14. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Policy has no candidates | Criteria too narrow, wrong format, or naming mismatch | Check supported fields and name/path patterns |
| Unusually high candidate count | Broad regex, wrong threshold, or wrong repo assignment | Stop task, inspect expression/scope |
| Releases included in cleanup | Generic policy assigned to release repo or missing hold | Stop related schedules, check candidates/restore |
| Artifact not deleted despite sufficient age | Recent last downloaded or different criteria logic | Check metadata and AND/OR |
| Regex does not match | Matcher applied to different field or wrong escaping | Verify asset name/path and regex engine |
| One format fails | Format-specific criteria/behavior | Check version support, test separately |
| Cleanup task fails | Storage, DB, permissions, or task contention | Task/Nexus logs, DB/blob health |
| Disk does not shrink after cleanup | Blob store needs compaction/maintenance | Monitor maintenance tasks per docs |
| Consumer builds fail after cleanup | Dependency still in use or upstream down | Identify exact component and restore path |
| SBOM/signature lost with artifact | Unclear component grouping/cleanup scope | Review companion assets and holds |
| Cleanup runs slowly | High candidate volume or storage contention | Split scope, adjust schedule, evaluate resources |
| Results differ between runs | Last-download/repository data changed | Snapshot candidates and timestamps |

### 14.1. Accidental Deletion Runbook

1. Stop/disable the cleanup schedule or policy assignment per change process.
2. Record repository, component/asset identity, policy, task ID, and timestamp.
3. Identify affected consumers/deployments.
4. Check recoverable backups/snapshots per Nexus procedures.
5. Do not copy blobs directly into storage or manually edit the DB.
6. Recover via supported restore/import or republish from a trusted source.
7. Verify digests, metadata, SBOMs/signatures, and permissions.
8. Test consumer restore/pull/download.
9. Adjust policy, exceptions, and test in staging.
10. Document incident, root cause, owner, and preventive actions.

For proxy packages that can be re-fetched from upstream, confirm exact version and checksum before considering the cache recovered.

## 15. Practical Scenarios

**Scenario A.** A Maven snapshot is older than 30 days, but a CI branch still restores it.

**Answer:** Recent last downloaded or build references must be considered. Check request metadata and owner; do not look solely at component age.

**Scenario B.** Cleanup regex matches both releases and PR builds.

**Answer:** Stop the policy, pull the candidate list, and check the matcher field. Anchor the pattern, restrict prefixes/suffixes, and test negative examples before re-enabling.

**Scenario C.** A Docker tag is old, but its digest is still running in production.

**Answer:** Last downloaded may be old because nodes pulled it earlier. Cross-reference the deployment inventory by digest and place deployed/rollback digests on hold.

**Scenario D.** Proxy package cleaned up, but upstream has removed that version.

**Answer:** The package is unlikely to be re-fetched. Check upstream availability/SLA and build reproducibility; retain versions needed for old builds or back up before cleanup.

**Scenario E.** Cleanup task succeeded, yet blob store size barely changed.

**Answer:** Cleanup and storage compaction are two separate steps. Check maintenance/compaction appropriate for the blob store/version; do not delete blobs manually.

**Scenario F.** Release SBOM was deleted because its filename matched the CI regex.

**Answer:** Naming convention/matcher included release evidence. Adjust paths/regex, add holds, and verify artifacts, SBOMs, signatures, and manifests are kept together.

**Scenario G.** Age + last downloaded policy does not produce expected results.

**Answer:** Check AND/OR criteria combination per UI/version, timestamps/timezones, and whether fields are measured at component or asset level. Test in sandbox before production.

## 16. Retention Policy Acceptance Checklist

- [ ] Repositories classified by hosted/proxy and artifact lifecycle.
- [ ] Owners, retention rationale, and exception/hold processes defined.
- [ ] Age thresholds reflect support/rollback/build windows.
- [ ] Last downloaded understood as a request signal, not deployment proof.
- [ ] Client caches and deployment inventories checked.
- [ ] Asset-name matcher applies to the correct field in the Nexus version.
- [ ] Regex has tight boundaries and positive/negative tests.
- [ ] Format/version support verified for each cleanup criterion.
- [ ] Policies assigned to proper repositories; release repos do not receive CI rules.
- [ ] Multi-asset components, SBOMs, checksums, and signatures tested.
- [ ] Candidate preview/dry-run or sandbox review passed.
- [ ] Exceptions exist for deployed, rollback, legal/security holds, and release evidence.
- [ ] Cleanup tasks have owners, schedules, concurrency controls, and log reviews.
- [ ] Blob store compaction/maintenance understood as a separate step if needed.
- [ ] Backup/restore tested and accidental-deletion runbook in place.
- [ ] Canary rollout and storage/task monitoring established.
- [ ] Policies reviewed when changing Nexus version, formats, or naming conventions.

## 17. Conclusion

Effective retention requires combining business lifecycles with technical signals. Component age helps clean up long-lived artifacts; last downloaded indicates whether content was requested recently; asset-name matchers target CI, snapshots, or file types by convention. Each criterion has limits and must be verified against repository format/Nexus version.

Classify repositories, assign owners, protect releases/deployments/rollbacks via exceptions or holds, test candidate lists prior to cleanup, and roll out as a canary. After deletion, monitor blob store maintenance separately; do not manipulate blob files or the database directly. When age, usage, naming, approvals, and backups are managed together, Nexus can control storage growth while preserving artifacts needed for builds, releases, and investigations.
