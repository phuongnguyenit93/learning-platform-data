# Testing Cleanup Policies with Representative Data Before Production Use

Cleanup policies in Sonatype Nexus Repository remove unneeded components and assets from repositories, curb storage growth, and reduce the volume of data to manage. However, a misconfigured policy can accidentally delete an active dependency, a rollback version, or a Docker image still running in another environment. Creating a policy and seeing it validate in the UI does not prove the deletion scope aligns with organizational needs.

Before applying cleanup to repositories serving live builds and releases, test with a dataset representing how teams actually publish, download, retain versions, and deploy artifacts. This article explains how to construct test data, predefine keep/delete expectations, execute controlled cleanup, measure impacts on metadata and blob storage, and verify outcomes using real Maven, npm, and Docker clients.

After this lesson, learners can:

- Translate artifact retention requirements into testable cleanup criteria.
- Generate representative test data spanning ages, download histories, version types, and sizes.
- Capture pre- and post-cleanup inventories via UI and REST API.
- Test policies against pilot repositories, analyze outcomes, and detect unintended deletions.
- Distinguish component deletion from physical space reclamation in blob stores.
- Establish go/no-go criteria and roll out policies per repository in production.

## 1. At what layers must cleanup be verified?

A cleanup run has at least three distinct outcomes to verify:

1. **Policy outcome:** which components are selected for deletion based on criteria and the attached repository.
2. **Repository outcome:** which components/assets remain queryable after the task runs; whether clients can still download retained artifacts.
3. **Storage outcome:** whether physical blob store capacity is actually reclaimed after an appropriate compaction step.

Cleanup policies apply to repositories holding content, such as hosted or proxy repositories depending on format and version. Group repositories are aggregated access points; they do not hold independent content copies to clean up. When clients consume artifacts via a group, identify which hosted/proxy members actually hold the components and check results on both member repositories and the group endpoint.

```mermaid
flowchart TD
  A[Finalize retention requirements] --> B[Create pilot repositories and representative data]
  B --> C[Capture pre-cleanup inventory and checksums]
  C --> D[Create policy and attach to pilot repository]
  D --> E[Run Cleanup repositories task]
  E --> F{Keep/delete results match expectations?}
  F -->|No| G[Halt rollout, analyze policy and data]
  F -->|Yes| H[Test clients and builds/deploys]
  H --> I[Run Compact blob store if supported]
  I --> J[Measure storage, save evidence, and approve]
```

Do not rely solely on component counts or disk usage as proof of success. A policy might delete the right components without reclaiming physical space yet; conversely, shrinking disk usage does not prove critical artifacts survived intact.

## 2. Define retention requirements before creating policies

Before configuring anything, ask repository owners which artifacts must remain and why. Key questions requiring clear answers include:

- Which artifacts are currently built, deployed, or running in production?
- How many days of history must be retained for rollbacks or build reproduction?
- Do released versions have different retention lifetimes than snapshots, prereleases, or test builds?
- Which artifacts must be retained for audit, contractual, or security policy requirements?
- Are any dependencies required offline or during upstream outages?
- Which repositories are authoritative sources (hosted), and which merely cache upstreams (proxy)?
- Who owns approving exceptions and handling recovery requests?

Turn those answers into a retention matrix rather than applying a single global TTL across Nexus.

| Data category | Examples | Retention rule to finalize |
|---|---|---|
| Production releases | Maven releases, published npm packages, running Docker images | Retain per rollback, support, and audit windows; explicitly list protected versions |
| Older releases | Superseded versions still eligible for rollback | Retain minimum days or version counts approved by service owners |
| Snapshots/prereleases | Maven SNAPSHOTs, preview packages, feature-branch images | Eligible for faster cleanup once confirmed no active pipeline depends on them |
| Ephemeral builds | Pull request artifacts, test branches, short-lived CI jobs | Enforce naming/version conventions and short TTLs; confirm no overlap with release namespaces |
| Proxy dependency caches | Public packages fetched through proxies | Allow re-download if upstream is available; retain longer if builds must survive upstream outages |
| Special-requirement artifacts | Releases tied to incident investigation, audits, or customer support | Manage in dedicated repositories or archival processes with explicit owners and exceptions |

A cleanup policy automates agreed decisions. It does not inherently know which artifacts are live in production, which serve as the last-known-good rollback, or which are contractually bound. Represent exceptions through dedicated repositories, naming/versioning conventions, or separately tested policies; never rely on unproven assumptions about how regex patterns or combined policy criteria behave.

## 3. Prepare a safe pilot environment

### 3.1. Use independent test repositories

Create pilot repositories in a Nexus staging or test environment matching production in version, repository format, blob store type, and configuration. Use a dedicated blob store if possible so capacity metrics do not mix with live data. Use clear names, such as:

- `cleanup-pilot-maven-hosted`
- `cleanup-pilot-npm-hosted`
- `cleanup-pilot-docker-hosted`
- `cleanup-pilot-maven-proxy`

Never attach an experimental policy to a production repository "to see what it deletes." Cleanup mutates data; once components are deleted and the blob store is compacted, recovery may depend on backups or re-publishing/re-fetching artifacts.

If using a staging instance restored from production, first confirm staging has an isolated database and blob store. Never allow staging to accidentally share a blob store or database with production. Check hostnames, credentials, outbound network access, and write permissions so test pipelines cannot publish to real repositories.

### 3.2. Select representative data

The pilot dataset must reflect both the scale and shape of production data. Creating a handful of tiny components is insufficient to surface impacts on Maven metadata, shared Docker layers, or task runtime.

For each format, populate:

- Newly created components, older components recently downloaded, and older components untouched for a long time.
- Multiple versions of the same component/package/image, spanning retained versions, eligible deletions, and boundary versions near the age threshold.
- Artifacts with multiple assets, classifiers, or accompanying metadata.
- Large and small artifacts, duplicate layers/blobs, or multiple tags referencing shared Docker content.
- Component/asset names containing special characters, scopes, namespaces, or tags matching production conventions.
- Artifacts accessed via group repositories as well as directly from member repositories.

Generate data using the exact publishing workflows teams use: Maven deploy, npm publish, and Docker push. This preserves accurate metadata structures and component-to-asset relationships. Synthetic data can be added to increase scale, but never create files directly inside blob stores or edit the database manually.

### 3.3. Test data matrix

Before uploading, tabulate expected outcomes per test case. For example:

| Test ID | Artifact | Data age | Access history | Expectation |
|---|---|---|---|---|
| M-01 | Maven `org.example:service-api:4.2.0` | New | Downloaded today | Keep |
| M-02 | Maven `org.example:service-api:3.8.0` | Old | Recently downloaded | Keep per rollback exception |
| M-03 | Maven `org.example:service-api:2.1.0-SNAPSHOT` | Old | Not downloaded in test window | Delete if snapshot policy permits |
| M-04 | Maven test component past age threshold | Very old | Not downloaded | Delete |
| N-01 | npm `@example/ui-kit@5.1.0` | New | Downloaded today | Keep |
| N-02 | npm `@example/ui-kit@2.0.0` | Old | Not downloaded | Delete unless under protected release |
| D-01 | Docker `payments:stable` | New | Pulled today | Keep |
| D-02 | Docker `payments:rollback-2025` | Old | Not pulled recently | Keep per rollback exception |
| D-03 | Docker expired temporary build tag | Old | Not pulled | Delete per confirmed policy |
| P-01 | Public dependency via proxy | Cached | Recently downloaded | Keep per cache policy |
| P-02 | Public dependency via proxy | Cached long ago | Not downloaded | Eligible for deletion and re-fetch if upstream available |

Age labels in the table are design placeholders. During execution, use real timestamps and thresholds matching your policy; place test items on both sides of each threshold plus at least one boundary item near the cutoff to catch off-by-one day, timezone, or task scheduling discrepancies.

## 4. Generate representative data for Maven, npm, and Docker

### 4.1. Maven

Publish multiple versions of the same Maven coordinates to the pilot hosted repository. Include POM, JAR, and classifiers like `sources`/`javadoc` if used in your environment. Create both releases and snapshots according to supported version policies. Download select versions through the group/proxy endpoint so Nexus records usage history, leaving others unaccessed.

Example Maven publish command:

```bash
mvn deploy \
  -DaltDeploymentRepository=cleanup-pilot::default::https://nexus.example.net/repository/cleanup-pilot-maven-hosted/
```

This command only illustrates the endpoint; real setups require `distributionManagement` or `altDeploymentRepository` compatible with your Maven version and credentials stored securely in `settings.xml`. Never pass passwords directly on the command line or commit credentials to source control.

Verify after publishing:

- POM and binary share identical coordinates and version.
- Maven metadata reflects published versions.
- Download select versions via the endpoint production clients will use.
- Mark versions retained for rollback even without recent downloads.

Do not inspect only a single JAR. Cleaning up a component can affect multiple assets under that component; confirm policies act on the right component without leaving metadata pointing to deleted assets.

### 4.2. npm

Publish test packages across multiple versions, including both scoped and unscoped packages if production uses both. Download select versions via the group registry to build access history. Inspect both package metadata and tarballs.

Example:

```bash
npm publish --registry=https://nexus.example.net/repository/cleanup-pilot-npm-hosted/
npm view @example/ui-kit versions --registry=https://nexus.example.net/repository/npm-pilot-group/
npm pack @example/ui-kit@5.1.0 --registry=https://nexus.example.net/repository/npm-pilot-group/
```

Run commands inside a package directory containing a valid `package.json` with npm credentials configured in `.npmrc` or a secret store. `npm view` and `npm pack` test metadata and tarball downloads along the client path.

Include in the test set an older version needed for rollback, an older version eligible for cleanup, and a current version. Confirm post-cleanup metadata no longer advertises deleted versions while retained versions remain downloadable. For scoped packages, test URL-encoded slash paths through any reverse proxy layer used in production.

### 4.3. Docker

Push images with multiple tags and layers, covering current tags, rollback tags, and ephemeral build tags. If possible, push two tags pointing to the same image digest to test tag/manifest relationships, plus another image with distinct layers. Pull select tags through the Nexus registry endpoint and record digests.

Example:

```bash
docker tag payments:4.2.0 nexus.example.net:18444/cleanup-pilot/payments:stable
docker push nexus.example.net:18444/cleanup-pilot/payments:stable

docker tag payments:4.2.0 nexus.example.net:18444/cleanup-pilot/payments:rollback-2025
docker push nexus.example.net:18444/cleanup-pilot/payments:rollback-2025

docker pull nexus.example.net:18444/cleanup-pilot/payments:stable
```

Substitute hostnames, ports, and paths matching your actual Docker connector or reverse proxy strategy. Record digests pre-cleanup using `docker inspect` or `docker manifest inspect` depending on image type and client. Check all architectures for multi-platform images.

Docker requires dedicated testing because tags, manifests, and layers share references. Deleting one tag does not immediately reclaim every layer of that image; another tag or manifest may still reference a layer. Verify via digests and live pulls rather than relying solely on tag counts shown in the UI.

## 5. Capture inventory before running cleanup

Establish a clear baseline for before/after comparison. Record timestamp, repository name, intended policy, component count, asset count, storage usage reported by Nexus/blob store, and lists of artifacts expected to stay or be deleted.

The Nexus Repository REST API helps automate inventories. Example listing components in a repository:

```bash
curl -sS -u "$NEXUS_USER:$NEXUS_TOKEN" \
  "https://nexus.example.net/service/rest/v1/components?repository=cleanup-pilot-maven-hosted"
```

Responses may paginate via `continuationToken`; fetch all pages before concluding counts or full lists. Consult your running version's API reference to confirm schemas and parameters. Avoid printing credentials or sensitive internal data into shared logs.

For large inventories, store key fields such as repository, component ID, group/name/version, asset path, checksum, last modified, and size if returned by the API. REST API payloads can vary across formats; do not assume every field is populated for every repository.

Example listing assets:

```bash
curl -sS -u "$NEXUS_USER:$NEXUS_TOKEN" \
  "https://nexus.example.net/service/rest/v1/assets?repository=cleanup-pilot-maven-hosted"
```

Record checksums for critical artifacts. After cleanup, compare checksums and re-download from Nexus. If an artifact still appears in component search yet its asset cannot be downloaded, halt rollout and investigate.

For Docker, include manifest digests and key layer digests. For Maven, capture POM, JAR, and metadata; for npm, capture version metadata and tarballs. The baseline must explicitly include artifacts intentionally not downloaded recently that must survive for rollback or audit needs.

## 6. Create the policy and predict outcomes

In Nexus Repository, open **Administration → Repository → Cleanup Policies** (menu paths/names may vary by version), create a policy matching the repository format, and choose criteria supported by that version. Then attach the policy to the pilot repository.

Common criteria include component age, last downloaded date, regex matching component or asset names, and format-specific criteria such as Docker rules. Field names, units, supported operators, and criteria combination logic can vary by format and Nexus version; verify against the UI/API reference of your running environment.

Before running the task, write a per-component prediction table:

| Component | Policy criteria potentially matched | Expectation | Reason |
|---|---|---|---|
| `service-api:4.2.0` | Recent or recently downloaded | Keep | Active current release |
| `service-api:3.8.0` | Old, not recently downloaded | Keep | Protected rollback version |
| `service-api:2.1.0-SNAPSHOT` | Old and not downloaded | Delete | Expired test snapshot |
| `ui-kit@5.1.0` | Recent, downloaded | Keep | Active npm version |
| `ui-kit@2.0.0` | Old, not downloaded | Delete | No pipeline depends on it |
| `payments:stable` | Current tag | Keep | Production image |
| `payments:rollback-2025` | Old, rarely downloaded | Keep | Service-owner-confirmed rollback |
| `payments:pr-1842` | Ephemeral build tag, expired | Delete | Ephemeral build past lifecycle |

If your version's UI includes a preview/policy evaluation feature, run it first and save the output. If preview is unsupported, do not guess from policy names; rely on the staging pilot and baseline inventory as execution evidence. Never test a policy by attaching it to a production repository and inspecting what was deleted afterward.

### 6.1. Verify criteria combination logic

When a policy defines multiple criteria, verify how conditions combine in your Nexus version and format. Never assume "old AND not recently downloaded" versus "old OR not recently downloaded" without verifying. Seed test items matching only criterion A, only criterion B, both A and B, and neither. Run the pilot and compare against your prediction matrix.

For regex criteria, verify:

- Whether regex matches component names or asset paths.
- Whether matching is full-string or partial/substring.
- Escaping rules, case sensitivity, and special characters.
- Whether namespaces, scopes, or group paths are included or missed.
- Whether a pattern accidentally matches protected releases.

Do not deploy a broad regex across all formats without testing representative names first. To protect critical artifacts, prefer separate repositories or explicit, easily verifiable retention mechanisms rather than relying on negative lookaheads or unverified regex syntax in the UI.

### 6.2. Verify age and download history behavior

Create components before, past, and right at the age threshold. Download select components immediately prior to cleanup to confirm last-downloaded criteria track repository data accurately. Do not rely on build machine timestamps or CI publish timestamps; policies evaluate Nexus-recorded metadata.

If using last-downloaded criteria, verify whether every client/format updates download history as expected. Artifacts might be served through another proxy, intermediate cache, or external mirror, meaning Nexus counters may not reflect total organizational demand. For items with no download history at all, test explicitly how your Nexus version handles null last-downloaded timestamps.

## 7. Execute the cleanup task under control

Creating a cleanup policy and attaching it to a repository does not run it automatically. You must run the corresponding cleanup task or configured schedule. In Nexus Repository 3, the standard task is **Admin - Cleanup repositories using their associated policies**. Task names may vary by version.

Pilot procedure:

1. Confirm the pilot repository contains only test data and has the intended policy attached.
2. Capture the baseline inventory and verify backups or ability to rebuild test data.
3. Ensure no concurrent maintenance tasks run that could skew measurements.
4. Trigger the cleanup task manually in staging/pilot or via a controlled test schedule.
5. Monitor task status, runtime, logs, and per-repository errors.
6. After completion, capture a fresh inventory and compare it against predictions.
7. Proceed only if keep/delete results match expectations and client tests pass.

Do not judge a task solely by a "Success" status. A task can finish cleanly even when a policy targeted the wrong data. Conversely, some components may survive because criteria were not met, data remains referenced, or format errors occurred; read logs and inventories to explain every discrepancy.

### 7.1. Post-cleanup reconciliation

For each test ID, record:

- Does the component still appear in component search?
- Are child assets still downloadable?
- Does format metadata accurately reflect remaining versions?
- Do retained artifacts match baseline checksums?
- Are deleted artifacts still reachable via group endpoints or client caches?
- Are there any errors in task logs, Nexus logs, or client logs?

An artifact deleted from the repository may still linger in client caches, local Maven repositories, npm caches, or the Docker daemon. Therefore, verify downloads using a clean client or cleared client caches in the controlled pilot environment. Running a build on a machine with cached dependencies can falsely succeed even after Nexus deleted the artifact.

## 8. Verify blob store space reclamation

After cleanup deletes components, physical disk usage may not drop immediately. Nexus separates removing components/assets from repositories from reclaiming unreferenced blobs. On supported blob stores, the **Admin - Compact blob store** task reclaims capacity freed by cleanup.

Follow this sequence:

1. Wait for the cleanup task to finish and verify repository inventory.
2. Select the exact blob store backing the pilot repository.
3. Confirm the blob store type and Nexus version support compaction per Sonatype documentation.
4. Run Compact blob store within an appropriate maintenance window; monitor logs, duration, and errors.
5. Re-measure capacity using both Nexus metrics and underlying storage metrics.

Not all storage backends reclaim space the same way. For object storage or cloud services, check Nexus version support, delete markers, lifecycle rules, object versioning, and provider storage costs. Never manually delete objects or files inside a blob store to "clean up quickly"; out-of-band modifications can desynchronize the database and blob store.

If component counts drop while storage usage stays flat, inspect the compaction task, selected blob store, blobs still referenced by other components, shared Docker layers, backend versioning/retention, and metric refresh delays. Do not loop compaction repeatedly without identifying the cause.

## 9. Functional testing post-cleanup with real clients

Run tests through the exact endpoints developers and CI/CD use, typically group repositories or Docker registry endpoints. Test both retained artifacts and artifacts targeted for cleanup.

| Client | Verify retained artifacts | Verify cleaned-up artifacts |
|---|---|---|
| Maven | Resolve retained POM/JAR, classifiers, and versions; verify checksums | From a clean local repository, attempt resolving deleted versions and confirm Nexus no longer serves them |
| npm | `npm view`, `npm pack`, or `npm install` retained versions | From a clean cache, query/download deleted versions; confirm packument no longer advertises them |
| Docker | Pull retained tags/digests on a clean daemon; verify digests | Pull deleted tags and confirm manifests/layers are no longer served as before |
| REST API | Search components/assets and confirm metadata accuracy | Confirm deleted components/assets are absent from repository inventory |

Example Maven test:

```bash
mvn -U dependency:get \
  -Dartifact=org.example:service-api:4.2.0 \
  -DremoteRepositories=https://nexus.example.net/repository/maven-pilot-group/
```

Example npm test:

```bash
npm view @example/ui-kit@5.1.0 version \
  --registry=https://nexus.example.net/repository/npm-pilot-group/
npm pack @example/ui-kit@5.1.0 \
  --registry=https://nexus.example.net/repository/npm-pilot-group/
```

Example Docker test:

```bash
docker pull nexus.example.net:18444/cleanup-pilot/payments:stable
docker image inspect nexus.example.net:18444/cleanup-pilot/payments:stable
```

These commands are illustrative. Use the exact coordinates, registry, credentials, and endpoints of your pilot environment. When testing deleted artifacts, responses may be 404 or "not found" depending on format; what matters is that the artifact is no longer distributed from the cleaned-up repository while retained versions remain unaffected.

## 10. Go/no-go criteria

Consider a policy ready only when every mandatory condition is demonstrated:

| Criterion | GO when | NO-GO when |
|---|---|---|
| Accurate scope | Policy attaches only to intended repositories; no impact on others | Wrong repository, group member, or format |
| Accurate selection | All targeted artifacts deleted; all protected artifacts intact | Any production/rollback/audit artifact deleted, or expired items remain due to broken policy |
| Metadata | Maven/npm/Docker metadata aligns with remaining components/assets | Version lists, tags, or metadata reference unavailable content |
| Clients | Representative builds, publishes, and deploys succeed via real endpoints | Builds fail on deleted artifacts; client caches mask failures; publishing disrupted |
| Blob store | Compaction completes if backend supports it; storage metrics are explainable | Blob store errors, unexplained storage usage, or manual out-of-band deletions |
| Operations | Task logs, runtime, owner, and schedule documented | Task errors, runtime exceeds maintenance window, or missing alerts/owner |
| Recovery | Backup/restore or republish source tested and meets RPO/RTO | Unable to restore critical artifacts after cleanup/compaction |

A single small pilot pass is not enough if the dataset is too small or unrepresentative. If production holds millions of components, large Docker layers, or skewed download distributions, test at realistic scale and distribution to measure task duration, database load, I/O, and client impact.

## 11. Phased production rollout

After passing pilot GO criteria, roll out repository by repository instead of enabling one global policy system-wide:

1. Start with low-risk repositories that have explicit owner sign-off.
2. Back up both database and blob stores consistently per your Nexus version; verify restore or republish capability.
3. Record baseline inventory and storage metrics for the repository/blob store.
4. Name policies clearly to indicate format, target, and retention threshold; document the rationale for each criterion.
5. Attach the policy to one repository, run the task manually during low-traffic windows, and monitor closely.
6. Reconcile inventory, verify clients, and run compaction if applicable.
7. Review results with the owner before proceeding to the next repository.
8. Enable automated schedules only after several clean runs with alerting configured for task failures or abnormal durations.

Avoid rolling out cleanup simultaneously with major releases, blob store migrations, or Nexus upgrades unless interactions have been assessed. While cleanup runs, monitor CPU, heap, database connections, I/O, and repository response latency. If builds degrade, pause future scheduled runs and investigate before expanding scope.

### 11.1. Rollback and recovery

Disabling the cleanup schedule or detaching the policy halts future cleanups; it does not restore already-deleted components. If cleanup deleted the wrong data:

- Stop subsequent runs and preserve logs/task history.
- Identify affected components/assets from the baseline inventory.
- If blobs have not been compacted and a Sonatype-supported recovery procedure exists, follow instructions for your exact version.
- If compacted or data is gone, restore database and blob stores from a consistent recovery point, or republish/re-fetch from authoritative sources.
- Verify checksums, metadata, and clients before reopening pipelines.
- Fix the policy, reproduce the failing test case, and redeploy only after passing pilot GO criteria.

Never restore the database or blob store independently in an ad hoc manner; both reference each other. For proxy repositories, artifacts can be re-fetched from upstream if the remote remains reachable and accessible. For hosted repositories, an external publish source or backup is needed once blobs are physically deleted.

## 12. Common testing mistakes

1. **Using too little data.** Test sets lack old versions, boundary items, large artifacts, or multi-asset components, failing to mirror production.
2. **Omitting download history.** Policies rely on last-downloaded timestamps, yet no test data was ever downloaded, skewing results.
3. **Checking only the UI.** A visible component does not prove assets are downloadable; a vanished component does not prove blob space was reclaimed.
4. **Ignoring group repositories.** Cleanup runs on member repositories while clients hit groups; aggregated metadata may need separate checks.
5. **Overlooking client caches.** Builds still pass from local caches even after Nexus deleted required artifacts.
6. **Misreading regex or criteria combinations.** Policies select too broadly or miss intended components.
7. **Treating Docker tags as isolated blobs.** Layers can be shared across manifests/tags; verify digests and actual references.
8. **Expecting immediate disk shrinkage after cleanup.** Compaction tasks or storage backend reclamation may still be required.
9. **Testing cleanup in production to observe results.** Safe preview is unavailable if unsupported by your version; staging pilots are where verification belongs.
10. **Skipping restore tests.** Having backups without ever testing restore does not prove recoverability.

## 13. Practical checklist

- [ ] Repository owners and retention requirements are approved.
- [ ] Production, rollback, audit, and required dependency artifacts are identified.
- [ ] Staging/pilot uses database and blob stores isolated from production.
- [ ] Test data spans real formats, ages, download histories, versions, assets, tags, digests, and sizes.
- [ ] Keep/delete prediction matrix created for every component.
- [ ] Criteria combination logic, regex behavior, day units, and null download-history handling verified.
- [ ] Baseline components, assets, checksums, and capacity recorded.
- [ ] Cleanup task executed on pilot repositories and logs reviewed.
- [ ] Post-cleanup inventory compared against prediction matrix.
- [ ] Maven, npm, and Docker verified through real endpoints using clean clients.
- [ ] Blob store compacted if supported by backend/version and capacity re-measured.
- [ ] Restore/republish workflow tested and owners assigned.
- [ ] GO/NO-GO criteria, schedules, alerts, and per-repository rollout plan documented.

## References

- [Sonatype - Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): creating policies, criteria, and applying them to repositories.
- [Sonatype - Cleanup Policies: Managing Storage](https://help.sonatype.com/en/cleanup-policies---managing-storage.html): relationship between cleanup policies, cleanup tasks, and storage capacity.
- [Sonatype - Tasks](https://help.sonatype.com/en/tasks.html): creating, scheduling, monitoring, and inspecting tasks in Nexus Repository.
- [Sonatype - Blob Stores](https://help.sonatype.com/en/blob-stores.html): blob store types and artifact content storage.
- [Sonatype - Compact Blob Store Task](https://help.sonatype.com/en/compact-blob-store-task.html): reclaiming unreferenced blob capacity on supported backends.
- [Sonatype - Components REST API](https://help.sonatype.com/en/components-rest-api.html): listing components and paginating inventories.
- [Sonatype - Assets REST API](https://help.sonatype.com/en/assets-rest-api.html): listing assets in repositories.
- [Sonatype - Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): REST API schemas and endpoints by version.
