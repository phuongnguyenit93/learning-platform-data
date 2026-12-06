# Distinguishing Component Deletion from Individual Asset Deletion

> **Chapter:** Retention Policies  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Understanding the component–asset relationship in Sonatype Nexus Repository; choosing whether to delete an entire component or a single asset, using UI/REST APIs on the right target, evaluating shared-asset impacts, Trash/restore, cleanup policies, blob store compaction, and safe deletion workflows by format.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish components and assets in the Nexus data model.
2. Explain why a single component can contain multiple assets.
3. Choose component deletion or single-asset deletion according to intent.
4. Predict the impact of component deletion on associated assets.
5. Recognize that assets can be shared across multiple components, especially Docker layers.
6. Locate the exact component ID/asset ID before calling REST DELETE.
7. Distinguish manual deletion, cleanup policies, Trash, purge, and blob store compaction.
8. Identify repository type/edition/version limits for recoverability.
9. Test impacts across Maven, npm, Docker/OCI, Helm, and Raw.
10. Design approval, audit, backup, and retention workflows to prevent accidental deletion.

**Principle:** a component is a logical package/version unit; an asset is a specific file or content object belonging to a component. Deleting a component typically deletes its associated assets; deleting one asset affects only that specific asset. Always verify the exact target before acting.

## 2. How Do Components and Assets Differ?

In Nexus, a component represents a package at the format and coordinate/version level. An asset is a file stored and distributed for that component. A component typically groups metadata and one or more assets.

Maven example:

```text
Component:
  groupId: org.example
  artifactId: billing-client
  version: 2.4.1

Assets:
  billing-client-2.4.1.pom
  billing-client-2.4.1.jar
  billing-client-2.4.1-sources.jar
  billing-client-2.4.1-javadoc.jar
  checksum/metadata files (depending on format and publishing method)
```

npm example:
- Component: package name and version.
- Asset: package tarball, e.g., billing-client-2.4.1.tgz.

Docker example:
- Component: image/repository reference managed by Nexus.
- Assets: manifest, config, and associated layer blobs; some blobs may be shared across multiple images.

Raw example:
- Each file is typically an asset.
- Not every repository format has the same level of component grouping as Maven; check how Nexus represents that format.

### 2.1. One Component – Many Assets Relationship

```mermaid
flowchart TD
  C["Component: billing-client 2.4.1"] --> A1["Asset: POM"]
  C --> A2["Asset: main JAR"]
  C --> A3["Asset: sources JAR"]
  C --> A4["Asset: javadoc JAR"]
  C --> A5["Asset: checksum/metadata"]
```

If a Maven release is defective and the entire version must be removed, deleting the component is usually more appropriate than deleting individual files. If only an auxiliary file was mistakenly uploaded while other assets must continue being served, evaluate deleting that specific asset.

### 2.2. Shared Assets

A one-to-one relationship between assets and components does not always exist. In some formats, an asset can be referenced or shared by multiple components. Sonatype cites Docker layers as an example: deleting one Docker image component does not delete layers still used by other images.

Therefore:
- Deleting a component does not guarantee all associated physical blobs vanish immediately.
- Deleting one asset does not mean the entire package/version has vanished.
- Blob cleanup and storage reclamation are separate stages.
- Evaluate references and format-specific behavior before inferring reclaimed capacity.

## 3. When to Delete a Component?

Deleting a component is appropriate when removing an entire logical package/version from the repository.

Examples:
- A Maven version was published incorrectly or contains broken binaries.
- An npm version is revoked from an internal hosted repository.
- A Docker image tag/component is no longer permitted for distribution.
- A release candidate is rejected and must be removed from the candidate repository.
- An old version qualifies under a cleanup policy and is no longer needed for rollback.

When deleting a component, Nexus removes the component record and associated assets per format semantics. Some shared assets may persist if still referenced by other components.

In the UI, the Delete component action is only available for components in hosted or proxy repositories; a group repository is a consolidated read endpoint, not a place to manage/delete components directly. Deleting on a proxy is also not a mechanism to delete packages from the remote upstream. Trash/restore has a narrower scope: it only applies to eligible hosted repositories per version/entitlement.

### 3.1. Impact of Component Deletion

| Item | Typical Impact |
|---|---|
| Component record | Removed from active repository view |
| Associated assets | Deleted alongside the component per format relationships |
| Consumer resolution | May no longer download that version |
| Maven metadata/index | May require time/mechanism to update depending on repository/client |
| Shared Docker layers | May continue existing if other images still reference them |
| Search/cache | Results or metadata may need updating |
| Rollback | May lose download source for older versions if no copy remains |

Component deletion has a larger blast radius when the component holds multiple classifiers/assets. Before executing, inspect component details and the list of associated assets.

### 3.2. Component Deletion API

Nexus REST API provides the endpoint:

```http
DELETE /service/rest/v1/components/{id}
```

Example using an ID obtained from Search API or component details:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  -X DELETE \
  "https://nexus.example.com/service/rest/v1/components/COMPONENT_ID"
```

Per the Components API, this endpoint deletes a component along with its associated assets; a successful response is typically HTTP 204 No Content. [Sonatype — Components API](https://help.sonatype.com/en/components-api.html)

Do not guess or fabricate component IDs. Obtain the ID from Search API, component details, or the exact instance's API Reference; verify repository, format, name, and version before issuing DELETE.

## 4. When to Delete a Single Asset?

Deleting an asset is appropriate when only one specific file must be removed while keeping the component's other assets intact.

Examples:
- An auxiliary file was uploaded by mistake.
- One classifier artifact is wrong while other files must be retained.
- A single Raw file is no longer valid.
- A metadata or archive asset must be revoked via a dedicated workflow.

However, an asset may be essential for a package manager to consume the component. Accidentally deleting a POM, metadata, manifest, or tarball can prevent the component from resolving/installing even though the component record still exists.

### 4.1. Asset Deletion API

Nexus REST API provides the endpoint:

```http
DELETE /service/rest/v1/assets/{id}
```

Example:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  -X DELETE \
  "https://nexus.example.com/service/rest/v1/assets/ASSET_ID"
```

Per the Assets API, this endpoint deletes a specific asset and returns HTTP 204 upon success. On deployments supporting Trash, eligible hosted assets may be retained in Trash for a configured period for restoration. [Sonatype — Assets API](https://help.sonatype.com/en/assets-api.html)

The Asset ID must be obtained from the asset list/details; do not substitute a component ID. Before deleting, verify path, filename, repository, format, size, and checksum to confirm the exact file.

### 4.2. Risks of Deleting Individual Assets

| Deleted Asset | Potential Risk |
|---|---|
| Maven POM | Clients cannot read expected metadata/coordinates |
| Maven main JAR | Dependency lacks its primary binary |
| Sources/Javadoc JAR | Compilation may still work, but IDE/source docs are missing |
| npm tarball | Package version has metadata yet cannot be installed |
| Docker manifest | Tag/digest may fail to resolve |
| Shared Docker layer | Images depending on the layer may break if asset is deleted improperly |
| Helm chart archive | Cannot pull or install that chart version |
| Raw file | Direct URL returns not found |

Specific consequences depend on format, recipe, and reference relationships. Do not apply the same asset-deletion rule across all formats.

## 5. Comparing Component Deletion and Asset Deletion

| Criterion | Delete Component | Delete Asset |
|---|---|---|
| Unit | Logical package/version | Individual file/object |
| API | DELETE /components/{id} | DELETE /assets/{id} |
| Scope | Component and associated assets | One specified asset |
| When suitable | Revoking an entire version | Removing one specific file |
| Risk | Losing all related files | Component may lack required files |
| Pre-checks | Coordinates, version, asset list | Path, filename, checksum |
| Reclaim storage | Not necessarily immediate | Not necessarily immediate |
| Trash/restore | Depends on entitlement/version/repository | Depends on entitlement/version/repository |

Selection rules:
- To remove a complete package version: consider deleting the component.
- To remove a single file while confirming the component stays functional: consider deleting the asset.
- When unsure about file/package or image layer relationships: stop, inspect components/assets, and test in lab.
- If the sole goal is reducing storage: use cleanup policies and blob-store maintenance procedures, not ad-hoc manual file deletions.

## 6. Identifying the Right Target Before Deleting

### 6.1. Looking Up Components

Use Search API or the Browse UI:
1. Select the exact repository.
2. Filter by format.
3. Search for the component by coordinates/name/version.
4. Open component details.
5. Record the component ID.
6. Inspect all asset paths/IDs belonging to the component.
7. Cross-reference against release manifests or incident tickets.

Example searching by repository:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  "https://nexus.example.com/service/rest/v1/search?repository=maven-releases"
```

Exact query parameters must follow the running version's API Reference. Search results may be paginated; retrieve all pages before concluding a component or asset does not exist.

### 6.2. Looking Up Assets

Asset details typically show repository, format, path, content type, file size, blob created/updated, checksums, download URL, and associated component if the format provides associations.

These attributes help prevent accidentally deleting similarly named assets or identical filenames in another repository. [Sonatype — Viewing Asset Information](https://help.sonatype.com/en/viewing-asset-information.html)

### 6.3. Component IDs and Asset IDs Are Not Interchangeable

The two ID types have different endpoints and scopes. A component can contain multiple asset IDs. Taking an asset ID and calling the component endpoint will not target the right object; conversely, a component ID cannot be used to delete an individual asset.

Save a mapping prior to acting:

```text
Repository: maven-releases
Format: maven2
Component: org.example:billing-client:2.4.1
Component ID: <component-id>

Asset path                         Asset ID
------------------------------------------------
...billing-client-2.4.1.pom       <asset-id-1>
...billing-client-2.4.1.jar       <asset-id-2>
...sources.jar                    <asset-id-3>
...javadoc.jar                    <asset-id-4>
```

This is an illustrative table; actual IDs must be retrieved from Nexus.

## 7. Delete Permissions and Repository Scope

Not every user with browse/read access has delete permission. Effective permissions depend on repository, format, action, and endpoint type.

Repository view privileges typically take the form:

```text
nx-repository-view-<format>-<repository>-delete
```

Illustrative examples:
- nx-repository-view-maven2-maven-releases-delete
- nx-repository-view-npm-npm-hosted-delete
- nx-repository-view-raw-raw-archive-delete

IDs must be verified from Security → Privileges or the instance's API Reference. Do not grant delete across all repositories to a CI account that only needs to clean up one hosted repository.

Separation of duties:
- Consumer: read/browse.
- Publisher: add/read as needed.
- Cleanup operator: delete in designated repositories, if required.
- Administrator: configure cleanup policies/tasks and related administrative privileges.

A UI action may require different permissions than a REST endpoint; verify actual permissions and perform negative tests in lab. Never grant `nx-admin` merely to resolve a 403 error when deleting an asset.

## 8. Trash and Recoverability

### 8.1. What Is Trash?

According to current Sonatype documentation, **Trash is a new feature in Nexus Repository 3.99.0**, available under supported licensed entitlements such as Pro, Pro+, and Enterprise for Sonatype Cloud/Self-Hosted. Verify your instance's edition and version.

Trash stores deleted hosted repositories, components, and assets for a retention period so administrators can search and restore them:
- Delete component: component and associated assets enter Trash as a unit.
- Delete asset: only the selected asset enters Trash.
- Delete hosted repository: the repository moves to Trash.
- Entities no longer appear in normal active views while in Trash.

The default retention period is 30 days; self-hosted instances can configure 1 to 30 days via the `nexus.trash.retentionDays` property in `nexus.properties`, requiring a restart. [Sonatype — Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html)

### 8.2. Key Limitations

- Trash applies to hosted repositories and their contents.
- Proxy and group repositories are not restorable from Trash under this model.
- Cleanup policies and system-driven cleanup operations do not move deleted content into Trash.
- Once retention expires, the Purge task deletes database records and soft-deletes blob records.
- Blob storage may not decrease immediately; compact blob store frees soft-deleted blob data.
- Uploading new content to a path currently in Trash can render the old copy un-restorable; restore the old copy before uploading a replacement if you need to preserve data.

Do not assume every DELETE in every version/edition has Trash. On older Nexus versions or deployments without the entitlement, deletion may lack a corresponding UI recovery path. [Sonatype — Trash](https://help.sonatype.com/en/trash.html)

### 8.3. Differences Between Delete, Trash, Purge, and Compaction

```mermaid
flowchart TD
  A["Delete component/asset on hosted"] --> B["Trash if feature applies"]
  B --> C{"Within retention period?"}
  C -->|Yes| D["Administrator can restore"]
  C -->|Expired| E["Purge task"]
  E --> F["DB records removed; blobs soft-deleted"]
  F --> G["Blob store compaction"]
  G --> H["Physical storage reclaimed per backend"]
```

With cleanup policies or system cleanup, data may be soft-deleted via a separate workflow without appearing in Trash. Clearly distinguish Trash retention from artifact retention policies.

## 9. Cleanup Policies Are Not Like Manual Deletion

Cleanup policies automatically select components satisfying conditions such as age, release status, version type, last download, or format criteria. Administrators create policies, assign them to repositories, and configure cleanup tasks.

General workflow:
1. Create a cleanup policy matching format/retention.
2. Assign the policy to appropriate hosted or proxy repositories.
3. Preview results to inspect components expected to be selected.
4. Schedule/run the cleanup task.
5. Cleanup task marks components for soft deletion.
6. Cleanup unused asset blobs handles orphaned assets no longer needed.
7. Compact blob store at an appropriate time to reclaim storage.

Sonatype notes preview is a point-in-time snapshot, not an audit guaranteeing execution outcomes; content may change before the task runs. Criteria within one policy combine to select components meeting all conditions. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html)

### 9.1. Why Does Cleanup Usually Select Components?

Retention is usually decided by package version: keep the N latest versions, delete overly old snapshots, or remove components not downloaded within a time window. Selecting components preserves consistency better than deleting arbitrary individual files.

When a policy deletes a component, Nexus processes associated assets per format semantics and subsequently cleans up unreferenced assets/blobs. Some formats require additional tasks for orphaned assets; Docker has dedicated tasks/criteria for images/tags, manifests, and layers.

### 9.2. Previewing Before Applying to Production

Before running:
- Select the exact repository and format.
- Verify release/snapshot criteria.
- Verify version counts to retain.
- Inspect the list of components/paths planned for deletion.
- Cross-reference release lists, deployment inventories, and rollback windows.
- Test in a lab repository or low-risk phase.
- Record policy owner, timestamp, and preview results.

Do not treat preview as an immutable list: newly published/downloaded components or metadata changes before execution can make actual results differ.

### 9.3. Cleanup Administrative Privileges

Per Sonatype documentation:
- Creating/editing cleanup policies requires appropriate admin privileges.
- Assigning policies to repositories requires corresponding repository admin edit privileges.
- Modifying cleanup tasks requires appropriate task privileges, such as `nx-tasks-update` or `nx-tasks-all`.

Separate privileges for policy creation, repository editing, and task operations; do not grant broad permissions to service accounts used solely for dependency resolution.

## 10. Differences by Format

| Format | Component | Asset | Deletion Notes |
|---|---|---|---|
| Maven | GAV or package coordinates | POM, JAR, classifiers, metadata/checksums | Deleting component may remove all classifiers; deleting POM/JAR individually may break dependencies |
| npm | Package name/version | Tarball and associated metadata | Deleting tarball can make the version uninstallable |
| Docker/OCI | Image/repository/tag/digest per Nexus model | Manifest, config, layer blobs | Layers may be shared; deleting an image does not necessarily reclaim layers |
| Helm | Chart name/version | Chart archive or OCI artifacts | Deleting archive/manifest can prevent pulling that chart version |
| Raw | Typically each file is a separate asset | File at a specific path | Needs manifest/path convention to group multiple files of a release |
| NuGet/PyPI | Package/version | Nupkg, wheel/sdist, and format metadata | Deleting individual assets can allow package manager resolution while download fails |

Do not infer from filenames. Use Browse/component details/format APIs to verify true associations on the instance.

### 10.1. Docker Requires Special Caution

One image can share layers with other images. Deleting a component/image does not guarantee deleting layers referenced by other images. Docker cleanup may need to handle old tags/components, unreferenced manifests, orphaned layers, and digest-only references.

Sonatype's cleanup documentation warns that manifest requests by digest have no tag reference; tasks cleaning untagged manifests/images can impact consumers using digests directly. Therefore, only run Docker cleanup tasks once you understand digest-pinning strategies and deployment retention. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html)

## 11. Safe Deletion Workflow

### 11.1. Before Deleting

1. Confirm repository, format, and environment.
2. Obtain component ID or asset ID from the instance.
3. Open details and check coordinates/path/version and associated assets.
4. Cross-reference release manifests, deployment inventories, and rollback requirements.
5. Check whether the repository is hosted or proxy; whether Trash applies.
6. Verify endpoint/privileges and approver.
7. Export evidence: ID, path, size, checksum, publisher, timestamp, and ticket.
8. For Docker/shared assets, evaluate references and dependent images.
9. Test in lab if impact is broad or associations are unclear.

### 11.2. During Deletion

- Use component DELETE when removing a complete package/version.
- Use asset DELETE only when removing one specific file after impact analysis.
- Use cleanup policies for automated criteria-based retention.
- Use Trash/restore when supported and recovery from mistakes is needed.
- Never use direct database SQL to delete components/blobs.
- Never run compact blob store simply to test capacity reduction before evaluating retention and recoverability.

### 11.3. After Deleting

1. Verify component/asset no longer appears in active search/browse.
2. Check download endpoints return expected responses.
3. If Trash applies, verify the entity and restore expiration.
4. Verify consumers, builds, and deployments do not depend on the deleted file.
5. Monitor cleanup, orphan blob, and blob store compaction tasks on schedule.
6. Update release manifests/inventories and tickets.
7. Record operator, approval, endpoint, timestamp, and outcome.

HTTP 204 only indicates the DELETE request completed per API; it does not prove all physical storage has been reclaimed.

## 12. Practical Decision Examples

### Scenario A — Defective Maven Version

Component `org.example:billing-client:2.4.1` has POM, JAR, sources, and javadoc. The release is defective and must be completely revoked.

Actions:
- Verify component coordinates/repository/ID.
- Inspect all assets.
- Check which deployments used that version.
- If policy requires removal from hosted, delete the component.
- If Trash is supported, keep within the recovery window per policy.
- Release a new version and update consumers.
- Do not delete just the JAR and leave the POM behind as if the release were still valid.

### Scenario B — Wrong Maven Sources JAR

The main JAR and POM are valid; only the sources classifier was packaged incorrectly.

Actions:
- Confirm the exact sources asset ID.
- Check version immutability/redeploy policy.
- Evaluate whether clients/IDEs depend on the sources asset.
- Delete the individual asset if format/version policy permits; release a replacement classifier/version per release policy.
- Do not delete the entire component if the main binary is still used and policy allows keeping it.

### Scenario C — Old Docker Image Tag

An old image tag is no longer deployed, though its layers may be shared with other images.

Actions:
- Locate tag/component and digest.
- Check whether runtime uses tags or digests.
- Check whether other images share layers.
- Delete component/tag per policy.
- Run appropriate Docker cleanup tasks after evaluating digest-only consumers.
- Monitor compaction/actual usage; do not expect deleting a tag to instantly free all layers.

### Scenario D — Raw Release Containing One Wrong File

A release bundle consists of manifest, archive, and signature; only the archive was uploaded incorrectly.

Actions:
- Use the release manifest to identify exact path/hash.
- Delete the archive asset using the exact ID.
- Check whether the remaining manifest/signature would be misleading or must be updated/deleted in the same change.
- Upload replacement at a new version/path per immutable release policy.
- Record audit evidence and checksums.

### Scenario E — Cleanup Policy Mistakenly Flagged a Component

- Stop or adjust cleanup schedules per change process.
- If Trash is supported and this was an eligible manual deletion, check Trash; cleanup policies do not place items into Trash.
- Check backups/replicas and release evidence.
- Restore from Trash if present; otherwise republish from authoritative source.
- Fix criteria, preview, and test policy before re-scheduling.

## 13. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Component DELETE returns 403 | Missing delete privilege or wrong repository scope | Check roles, repository, format, and endpoint |
| Asset DELETE returns 404 | Wrong Asset ID, already deleted, or different endpoint/repo | Re-check Search/Asset details |
| Component deleted but some blobs still exist | Shared assets or not yet compacted | Check references, cleanup tasks, and blob store |
| Asset deletion broke package resolution | Deleted required POM/manifest/tarball | Restore if Trash exists; republish proper release |
| Item not found in Trash | Version/entitlement unsupported, non-hosted repo, or cleanup-driven delete | Check version, edition, and deletion path |
| Restore rejected | Retention expired, new upload on path, or missing permission | Check Trash state, write policy, and admin privileges |
| Disk usage unchanged after cleanup | Soft delete not compacted or blobs still referenced | Run compaction task per runbook and check storage backend |
| Cleanup preview differs from actual count | Preview is a snapshot; content changed before task ran | Compare timestamps, concurrency, and logs |
| Docker image still pulls by digest | Layers/manifests still referenced or cleanup task not run | Check tags, digests, shared layers, and cleanup tasks |
| Docker digest pull fails after cleanup | Task deleted manifests without tag references | Investigate cleanup task and digest-only deployments |
| Proxy asset deleted but reappears on fetch | Remote upstream still hosts artifact and proxy re-fetched it | Review proxy behavior and remote source |
| Component deleted on one instance, replica still has it | Cleanup does not propagate to replicated repositories | Configure separate cleanup on each instance |

Never use database deletion or manual filesystem/blob store operations to manage components. Use supported UI, REST APIs, and tasks so Nexus keeps metadata and blob references synchronized.

## 14. Lab: Controlled Component and Asset Deletion

**Context:** A lab Maven hosted repository contains a component with POM, JAR, and sources JAR. Also create a Raw component containing multiple files to compare the asset model.

### Part A — Observe Components/Assets

1. Publish a Maven test component.
2. Open component details and record component ID.
3. Record ID, path, size, and checksum of each asset.
4. Use Components API GET to verify associated assets.
5. Do not use admin credentials in scripts if a lab role has sufficient privileges.

### Part B — Delete a Single Asset

1. Select the sources JAR in lab.
2. Re-verify path, repository, and checksum.
3. Call DELETE asset endpoint with the exact asset ID.
4. Verify response and active search.
5. Verify main JAR/POM remain.
6. If the instance has Trash and the hosted asset qualifies, test restoring before retention expires.

### Part C — Delete a Component

1. Create another test component with multiple assets.
2. Get component ID and list all asset IDs.
3. Call DELETE component endpoint.
4. Verify component and associated assets no longer appear in active browse.
5. Check Trash if supported by feature.
6. Restore the component for comparison; re-check the asset list afterward.

### Part D — Cleanup Policy

1. Create a cleanup policy dedicated to the lab repository.
2. Select a criterion reproducible with test artifacts.
3. Preview results and save the list.
4. Assign policy to the lab repository.
5. Run the cleanup task per change/test plan.
6. Verify components are soft-deleted.
7. Run blob compaction only after lab confirms restore is not needed.
8. Compare metadata view and blob storage before/after.

### Lab Results Table

```text
Nexus version / edition: _________________________________
Repository / format: _____________________________________
Trash entitlement available: _____________________________
Component coordinates/name: ______________________________
Component ID: _____________________________________________
Asset count before delete: ________________________________
Target asset path/ID: _____________________________________
Single-asset delete result: _______________________________
Remaining component assets: _______________________________
Component delete result: __________________________________
Trash/restore result: _____________________________________
Cleanup policy / criteria: ________________________________
Preview component count: __________________________________
Actual cleanup count: _____________________________________
Blob compaction result: ___________________________________
Storage before/after: _____________________________________
Shared asset/Docker impact: ________________________________
Approval / evidence / owner: ______________________________
```

## 15. Self-Check Questions

1. How does a component differ from an asset?
2. Why can a single Maven component contain multiple assets?
3. What does the DELETE component endpoint delete?
4. What scope does the DELETE asset endpoint affect?
5. Why must you never use a component ID in place of an asset ID?
6. When is deleting a component more suitable than deleting individual assets?
7. In what cases can deleting an individual asset cause a package manager to fail?
8. Why can Docker layers remain after deleting an image component?
9. Which entity types does Trash support?
10. Starting from which Nexus version was Trash introduced per current documentation?
11. Does a cleanup policy move entities into Trash?
12. How does Purge differ from blob store compaction?
13. Why does HTTP 204 not mean disk space has been reclaimed?
14. Why is cleanup preview not a fixed audit?
15. Which privileges are needed to create policies, assign policies, and modify tasks?
16. Why must production cleanup inspect deployment inventories and rollback windows?
17. When must you restore before re-uploading to the same path?
18. What evidence must be preserved for a deletion change?

## 16. Official References

1. [Sonatype — Components API](https://help.sonatype.com/en/components-api.html) — retrieve component details and DELETE components along with associated assets.
2. [Sonatype — Assets API](https://help.sonatype.com/en/assets-api.html) — retrieve asset details and DELETE individual assets.
3. [Sonatype — Viewing Component Information](https://help.sonatype.com/en/viewing-component-information.html) — component/asset relationships and shared-asset notes.
4. [Sonatype — Viewing Asset Information](https://help.sonatype.com/en/viewing-asset-information.html) — path, content type, size, blob date, and checksums.
5. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — criteria, preview, cleanup tasks, soft delete, and blob compaction.
6. [Sonatype — Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html) — Trash, 1–30 day retention, restore, and purge; new feature in 3.99.0.
7. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — REST endpoints by version.
8. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html) — cleanup, purge, and compact blob store tasks.

> **Completion Criteria:** learners identify exact component IDs and asset IDs; explain the deletion scope of each endpoint; evaluate shared assets and format-specific impacts; know Trash has version/entitlement requirements and does not apply to cleanup policies; distinguish soft delete, purge, and compaction; perform positive/negative verification; and preserve complete deletion evidence.
