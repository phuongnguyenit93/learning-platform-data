# Managing Cache, Content Updates, and Unused Data

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service developer experience. Once documentation is built and published, the Platform team must ensure readers receive the latest version, the backend responds quickly, and storage does not accumulate obsolete sites indefinitely.

TechDocs operations fall into three areas:

- **Cache:** temporarily storing static assets to reduce read latency and storage load.
- **Content updates:** detecting changes in source, regenerating the site, and publishing the new version.
- **Data cleanup:** removing stale files that no longer belong to the current site and sites of decommissioned entities.

These three areas are related but distinct. Clearing cache does not create a new documentation build; publishing a new site does not automatically clean up orphaned sites; removing an entity from the Catalog should not be taken as proof that object storage has been cleaned up.

After this lesson, learners can distinguish cache layers, configure TTL/read timeout, design update pipelines, handle stale assets, establish orphan-site cleanup procedures, and control storage permissions.

## 2. Viewing the Full Lifecycle of a TechDocs Site

A site is identified by an entity in the Catalog, typically using the `namespace/kind/name` triplet as its storage key. Documentation source is prepared, the generator produces static files, the publisher stores the site, and the TechDocs backend serves those files to readers.

~~~mermaid
flowchart TD
  Source["Repository<br/>mkdocs.yml + docs/"]
  Trigger["Commit / pipeline trigger"]
  Generate["TechDocs generator"]
  Metadata["Static site + techdocs_metadata.json"]
  Publish["Publisher"]
  Storage["Canonical storage<br/>entity triplet"]
  Cache["Backend cache"]
  Reader["TechDocs Reader"]
  Cleanup["Cleanup / retention"]
  Catalog["Software Catalog inventory"]
  Source --> Trigger --> Generate --> Metadata --> Publish --> Storage
  Storage --> Cache
  Cache --> Reader
  Storage --> Reader
  Catalog --> Cleanup
  Cleanup --> Storage
~~~

In the Recommended model, CI/CD generates and publishes the site; the TechDocs backend primarily reads the site from the publisher. In the Basic model, the backend may perform builds when handling TechDocs requests. Regardless of model, the publisher remains the store for the static files served to readers.

A TechDocs site consists of HTML, CSS, images, static assets, and metadata required for rendering. Storage holds already-generated content; MkDocs does not rebuild an individual page every time a user opens it.

## 3. Distinguishing Cache Layers

| Layer | Contents | Purpose | How updated |
| --- | --- | --- | --- |
| **Generated site storage** | Published static site and build metadata | Canonical content source read by TechDocs backend | Regenerate and republish |
| **TechDocs backend cache** | Static assets fetched by backend from publisher | Reduce latency when reading external object storage | TTL and TechDocs invalidation mechanism |
| **Frontend/browser cache** | Resources retained by browser via HTTP/browser mechanisms | Reduce load when users revisit pages | Per response/cache policy and frontend behavior |
| **CDN/reverse proxy cache** | Responses or static assets stored by proxies | Reduce latency at the network layer | Per organization's CDN/proxy configuration |
| **Search index** | Content indexed by the Search collator | Documentation search | Per schedule or reindex procedure |

Generated site storage and backend cache are two separate layers. The publisher holds the published site; backend cache holds a copy to accelerate retrieval. The search index is also separate derived data, not part of the publisher.

Do not wipe the entire cache on every new repository commit. TechDocs tracks build metadata to identify site versions; the frontend can compare the build timestamp in cached metadata against canonical metadata in storage and automatically invalidate when a new version is detected.

## 4. Configuring TechDocs Backend Cache

### 4.1. Prerequisites

Backstage documentation recommends configuring `techdocs.cache` when using an **external publisher** such as GCS, S3, or Azure Blob Storage. `backend.cache` must be configured with a valid cache store. Simply adding `techdocs.cache.ttl` without an underlying backend cache store will not provide a complete backend cache.

Example TechDocs configuration snippet:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
  cache:
    ttl: 3600000
    readTimeout: 1000
~~~

In this example, `ttl` is the static asset cache duration in milliseconds; 3,600,000 milliseconds equals one hour. `readTimeout` is the maximum time the backend waits for the cache to return a result before proceeding as a cache miss.

At the same time, configure `backend.cache` according to the cache store deployed in the application, such as a shared cache across backend replicas. Specific store configuration depends on the Backstage version and your organization's infrastructure; do not copy Redis or memory store config from another app without checking the corresponding schema and packages.

### 4.2. TTL

`techdocs.cache.ttl` specifies how many milliseconds a static asset is retained in cache. When cached metadata has a different build timestamp than canonical metadata in the publisher, the frontend can detect that content has changed and invalidate the stale cache entry.

~~~yaml
techdocs:
  cache:
    ttl: 86400000
~~~

The value above equals 24 hours. A long TTL can reduce storage reads; the build-time comparison mechanism helps detect new site versions without requiring an ultra-short TTL just to avoid stale content.

Choose TTL based on documentation update frequency, publisher latency, cache sharing across backend replicas, runbook freshness requirements, and request/cache storage costs. No single TTL fits all documentation types.

### 4.3. Read Timeout

`techdocs.cache.readTimeout` specifies how long the backend waits for the cache to respond. The default value in the configuration documentation is 1000 milliseconds.

~~~yaml
techdocs:
  cache:
    ttl: 3600000
    readTimeout: 500
~~~

If the cache store does not respond within this duration, the backend proceeds as if the object were absent from cache and can fetch content from the canonical publisher. Timeout is neither documentation build timeout nor TTL.

Setting timeout too low can cause cache hits to be treated as misses under heavy load. Setting timeout too high can slow user requests when the cache store has an outage. Measure actual latency before tuning.

### 4.4. Cache Is Only a Reproducible Copy

The publisher is the canonical static site source. Backend cache can be refreshed or rebuilt from the publisher. Never treat backend cache as the sole store for documentation, and never delete publisher storage to resolve a cache issue.

In multi-replica environments, a shared cache store gives instances more consistent behavior. If each replica maintains an independent in-memory cache, instances may exhibit differing hit/miss rates and freshness; understand your cache topology before deploying.

## 5. Content Updates in Basic and Recommended Setups

### 5.1. Basic: Backend Local Builder

With `techdocs.builder: 'local'`, the TechDocs backend can prepare source, generate, and publish when a user opens the site or when synchronization flows are invoked according to the running version's mechanism.

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
~~~

Operational flow:

1. Owner updates Markdown, `mkdocs.yml`, or docs assets in the repository.
2. Changes are committed and available at the entity's source location.
3. When TechDocs backend processes the site via the local builder, it prepares source and checks/builds per the build strategy.
4. Generator produces the new static site.
5. Publisher stores the site and build metadata.
6. Reader receives updated content per freshness/invalidation mechanisms.

The local builder is convenient for development and experimentation. In production with many repositories or multiple backend replicas, a CI/CD external builder is usually easier to control for resources, dependencies, and release timing.

### 5.2. Recommended: External Builder and CI/CD

With `techdocs.builder: 'external'`, the backend assumes CI/CD has already generated and published the site. The backend only reads content from the publisher; opening the page or clicking Refresh in Reader cannot produce a new build if the pipeline has not run.

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
~~~

The pipeline should trigger when documentation or build configuration changes, such as `docs/**`, `mkdocs.yml`, image files, and included files used by docs. Rebuilding is unnecessary when source code unrelated to docs changes, if repository path-filter rules allow skipping it.

### 5.3. Generating and Publishing with TechDocs CLI

~~~sh
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
npx @techdocs/cli publish --publisher-type awsS3 --storage-name backstage-techdocs --entity commerce/Component/payments-api --directory ./site --skip-if-unchanged
~~~

The pipeline must check out the right source, install compatible engine/plugins, and provide publisher credentials. The entity triplet must match `namespace/kind/name` in the Catalog. The example above uses `commerce/Component/payments-api`.

`generate` computes a content hash (ETag) for the generated site. When `publish` includes `--skip-if-unchanged`, the CLI compares the ETag against the published version and skips uploading if content is unchanged. This allows pipelines to run on commits without re-uploading the entire site if build outputs are identical.

### 5.4. Controlled Update Workflow

A production pipeline should check out the release commit, install dependencies from a lockfile or pinned generator image, generate the site, validate build output and metadata, publish to the exact entity triplet, record commit SHA/pipeline run/publish timestamp, and verify the TechDocs page.

Publish only when generation succeeds. If the build fails, preserve the last successful site in storage and report pipeline status; never replace valid content with a broken partial build.

## 6. Stale Assets During Republishing

A new site may no longer contain files present in an earlier version—for instance, renaming `deployment.md` to `release.md`, deleting unused images, removing pages from navigation, or restructuring docs so old assets are no longer referenced.

When publishing a new version, the publisher must clean up old objects that no longer belong to the current site. Uploading new files without deleting old ones allows object storage to accumulate unreferenced assets.

### Relevant S3 Permissions

Per TechDocs AWS S3 documentation, the write/publish identity requires appropriate minimum permissions for:

| IAM action | Purpose |
| --- | --- |
| `s3:ListBucket` | Read object metadata/listings in the bucket |
| `s3:PutObject` | Upload static files |
| `s3:DeleteObject` | Delete old objects when republishing |
| `s3:DeleteObjectVersion` | Delete old object versions when bucket versioning is enabled and the publisher cleans up stale content |

The TechDocs backend's read-only identity typically needs `s3:ListBucket` and `s3:GetObject`. Separating the CI publisher identity with write/delete permissions from the backend reader identity with read-only permissions reduces blast radius if credentials are exposed.

Do not grant delete permissions to every service just to fix a 404 error. First determine whether the publisher actually needs to clean stale assets in the publish flow, and restrict IAM resources to the TechDocs bucket/prefix.

### Bucket Versioning and Retention

If S3 versioning is enabled, deleting a current object may create a delete marker while older object versions remain stored. Cleanup procedures must account for versioning, retention, and recovery requirements before purging older versions.

Object storage lifecycle policies can manage noncurrent versions according to organization-approved retention periods. Do not set lifecycles too short, or rollbacks and incident investigations may lack needed data.

## 7. Refresh and Verifying New Content

TechDocs stores build metadata alongside the static site. When the Reader detects that cached metadata's build timestamp differs from canonical metadata in storage, the frontend can identify the site as stale and offer a Refresh action to load the new content.

Refreshing in the Reader and rebuilding are two distinct operations:

- **Refresh Reader:** reloads the currently viewed content after a new publish.
- **Generate:** runs the engine to build the static site from source.
- **Publish:** writes the new site to publisher storage.

With the external builder, clicking Refresh does not replace the generate/publish pipeline. If CI has not run or publishing failed, the Reader cannot produce a new version on its own.

Verification checklist after an update:

1. Confirm the commit containing docs changes landed on the branch tracked by the pipeline.
2. Confirm the pipeline ran for the right repository and entity.
3. Confirm both `generate` and `publish` steps succeeded.
4. Check `techdocs_metadata.json` or corresponding build metadata in the published site.
5. Open the entity page and use Refresh if the Reader displays an older version.
6. Navigate directly to the edited page and verify images, internal links, and navigation.

Do not manually purge cache before every refresh. Only if canonical metadata changed while the Reader continues serving stale content should you investigate the cache store, proxy/CDN, and response headers.

## 8. Distinguishing TechDocs Cache from CDN/Browser Cache

`techdocs.cache` configures caching in the TechDocs backend. CDNs, reverse proxies, and browsers maintain their own cache policies. TechDocs's build metadata comparison mechanism does not necessarily govern caches managed by your organization's network infrastructure.

When a CDN or reverse proxy is present, identify which endpoints are cached, verify cache keys include the entity triplet and appropriate asset paths, ensure metadata used to detect new builds is not retained longer than desired policy, and consider entity-path purging after publish if the CDN does not revalidate appropriately.

Do not purge the entire CDN for every minor change if purging can be scoped by entity. When users see new pages with old images—or vice versa—inspect each cache layer individually rather than concluding the publisher failed to update.

## 9. Unused Sites and Orphaned Data

A site may no longer be needed when a Component is retired and unregistered from the Catalog, a repository is archived/deleted, documentation moves to another entity, an entity changes `namespace/kind/name`, or a test site reaches its retention limit.

Catalog inventory and publisher storage are two separate data stores. When an entity is removed from the Catalog, do not assume published objects in GCS/S3/Azure/local filesystem are deleted automatically. Maintain a dedicated cleanup process to avoid orphaned objects while preventing accidental deletion of still-referenced sites.

### 9.1. Identifying the Storage Key

Each site corresponds to an entity triplet:

~~~text
<namespace>/<kind>/<name>/
~~~

Example:

~~~text
commerce/component/payments-api/
~~~

Actual path format depends on the TechDocs version. Newer versions support case-insensitive entity triplet paths; systems upgraded from older versions may retain objects in case-sensitive format. Never delete prefixes based on guesswork; check the version and `legacyUseCaseSensitiveTripletPaths` configuration first.

### 9.2. Orphan Site Cleanup Procedure

A safe procedure can be divided into steps:

1. **Inventory:** retrieve the list of existing entities and entities with TechDocs references.
2. **Candidate discovery:** list site triplets in storage and compare against the inventory.
3. **Owner validation:** confirm the entity is genuinely retired/unregistered, not suffering a temporary ingestion error or namespace move.
4. **Grace period:** mark candidates and wait through a retention window before deleting.
5. **Dry run:** list exact prefixes/objects, byte size, and file counts to be deleted.
6. **Approval:** require owner or Platform sign-off per organizational policy.
7. **Backup/archive:** retain a snapshot if required by retention or audit policy.
8. **Delete:** remove the exact entity prefix via the provider's API/storage tooling.
9. **Verify:** confirm objects are gone and TechDocs no longer serves the old site.
10. **Search cleanup:** check the TechDocs search index and re-run indexing per the configured schedule/mechanism if needed.

~~~mermaid
flowchart TD
  Inventory["Catalog entity inventory"]
  Storage["Publisher storage inventory"]
  Compare["Compare entity triplets"]
  Candidate["Orphan candidate"]
  Owner["Confirm owner / retire status"]
  Wait["Grace period + dry run"]
  Approve{"Approved for deletion?"}
  Archive["Archive / backup if needed"]
  Delete["Delete exact entity prefix"]
  Verify["Verify storage, Reader, and Search"]
  Keep["Keep site and re-evaluate"]
  Inventory --> Compare
  Storage --> Compare
  Compare --> Candidate --> Owner --> Wait --> Approve
  Approve -->|Yes| Archive --> Delete --> Verify
  Approve -->|No| Keep
~~~

Never run a bucket-wide recursive deletion to clean up one entity. Always determine the exact `namespace/kind/name` and limit operations to the approved site's prefix.

### 9.3. Cleaning Up Old Sites When Entities Are Renamed

If an entity is renamed or changes namespace, the Catalog treats it as a different entity reference. The new pipeline publishes the site under the new triplet, while objects for the old triplet may remain in storage.

Identify both the old and new entities; verify documentation is published and readable under the new triplet; update links/relations; retain the old site during a grace period to support rollback; once owner confirms, clean up the old prefix and check Search.

Do not delete the old prefix immediately after the first publish under the new entity; first verify the new site has complete content and users have transitioned to the new path.

## 10. CLI Cleanup and Migration: Using Each Command for Its Intended Purpose

TechDocs CLI provides commands such as `generate`, `publish`, `serve`, and `migrate`. Do not confuse the migration command with a general cleanup command for retired sites.

### 10.1. The `--skip-if-unchanged` Option

This option is used during publish to skip uploading if the generated site's content hash/ETag matches the already published version:

~~~sh
npx @techdocs/cli generate --no-docker
npx @techdocs/cli publish --publisher-type awsS3 --storage-name backstage-techdocs --entity commerce/Component/payments-api --skip-if-unchanged
~~~

This is a publish optimization, not orphan-site cleanup. When content changes, the CLI publishes the new site; the publisher needs stale-asset deletion permissions per provider.

### 10.2. `migrate --removeOriginal`

The `migrate` command serves one specific use case: migrating legacy TechDocs objects stored with case-sensitive entity triplets to the lowercase paths used in newer versions.

~~~sh
npx @techdocs/cli migrate --publisher-type awsS3 --storage-name backstage-techdocs --verbose
~~~

After verifying the new sites work and Backstage is upgraded accordingly, you can re-run with `--removeOriginal` to remove objects at the legacy paths:

~~~sh
npx @techdocs/cli migrate --publisher-type awsS3 --storage-name backstage-techdocs --removeOriginal --verbose
~~~

`--removeOriginal` deletes old data and requires backups, version checks, permission verification, and controlled execution. It is not a generic command to delete any arbitrary TechDocs site when an entity is unregistered.

### 10.3. General Cleanup

The CLI reference does not describe a generic `techdocs-cli delete` command to automatically discover all retired entities and clean up sites. For routine cleanup, use an inventory/dry-run/approval workflow with your publisher's object management tools, or build a controlled internal job.

If building a custom cleanup job, accept only verified entity lists, normalize entity triplets according to the TechDocs version, delete only prefixes constructed from validated entity references, default to dry-run mode, emit audit logs, and cap objects/deletions per run.

## 11. Search Index and Derived Data

If Backstage Search includes the TechDocs collator, TechDocs content is indexed for search. This is derived data distinct from the site in publisher storage.

When updating or deleting a site, check the TechDocs search collator schedule, confirm new content gets indexed after publishing, and verify old search results disappear after the corresponding indexing cycle. If Search uses a custom backend or scheduler, monitor task status and indexing errors separately.

Do not delete the search index to fix Reader displaying an old site; first check the publisher, build metadata, and backend cache. Conversely, deleting objects from storage does not guarantee all search results vanish at that exact moment.

## 12. Security and Permissions During Publish/Cleanup

| Principal | Typically required permissions | Should not have by default |
| --- | --- | --- |
| CI publisher | Read source, generate, list, and write objects; delete stale objects on republish if publisher requires it | Delete entire bucket or administer cloud account |
| TechDocs backend reader | Read metadata and static assets from publisher | Write/delete objects under external builder model |
| Cleanup job | List and delete only approved prefixes | Delete entire storage |
| Developer/owner | Update docs source via SCM workflow | Direct cloud storage credentials |

For AWS S3, TechDocs documentation explicitly lists `DeleteObject` and `DeleteObjectVersion` permissions for removing stale content during republishes. For other providers, grant equivalent delete permissions to the publisher/cleanup identity scoped to the target container/bucket and provider policy.

Principles:

- Use IAM roles/workload identity or a secret manager instead of static access keys wherever possible.
- Separate reader, publisher, and cleanup identities.
- Restrict scope by bucket/prefix and environment.
- Enable audit logging for object deletions.
- Use object versioning/backup/retention if recovery capability is required.
- Do not treat cache invalidation as an access-control mechanism.

## 13. Monitoring Freshness, Cache, and Storage

| Metric | Meaning | Signal requiring investigation |
| --- | --- | --- |
| Last publish timestamp per entity | Site freshness | Production entity unpublished for too long |
| Build age | Time since last successful generation | Runbook older than operational threshold |
| Generate pipeline success rate | Build stability | Spike in MkDocs/plugin failures |
| Publish success rate | Ability to update storage | `AccessDenied`, timeouts, quotas |
| Cache hit ratio and latency | Backend cache effectiveness | Rising cache misses or read timeouts |
| Publisher read latency | Time for backend to fetch assets | Slow storage/network |
| Object count and size per entity | Storage footprint | Abnormal growth or orphaned sites |
| Orphan candidate count | Data potentially needing cleanup | Continuous upward trend over time |
| TechDocs search indexing lag | Freshness of search results | Search returning stale content |

Categorize by entity owner, namespace, environment, and criticality. A rarely changing onboarding doc does not require the same freshness threshold as a production incident runbook.

### Reference Freshness Rules

- Production-critical documentation: assigned owner and scheduled review cadence.
- Runbooks: reviewed after operational changes or major incidents.
- Development documentation: updated in the same pull request as API/config changes.
- Experimental documentation: has an expiration date and archival procedure.

These are internal policies to agree upon with service owners; TechDocs does not automatically determine which content is business-obsolete based solely on age.

## 14. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Users still see old page after commit | Pipeline has not published or Reader is using stale cache | Check pipeline, build metadata, and Refresh |
| Refresh does not bring in new content | New version has not been generated/published | Check CI when using external builder |
| Cache always misses | Backend cache store misconfigured/down or unstable keys | Check `backend.cache`, logs, and cache topology |
| Slow requests when cache fails | `readTimeout` too high or cache service unresponsive | Measure latency and tune `readTimeout` |
| Stale cache does not invalidate | Canonical metadata unchanged or independent proxy/CDN cache | Inspect build metadata and each cache layer |
| Publish fails deleting old files | CI identity lacks delete permissions | Check `DeleteObject`/`DeleteObjectVersion` or equivalent permissions |
| New site has pages but misses images | Asset paths or incomplete publish | Check generate output, storage prefix, and publish logs |
| Storage grows even as sites update | Stale assets, object versions, or orphan sites | Check versioning, delete permissions, and inventory |
| Entity deleted but objects remain | Catalog and publisher storage are managed separately | Add entity to cleanup inventory |
| New site after rename, old site still exists | Old triplet not cleaned up yet | Wait grace period, verify new site, then clean old prefix |
| Search still returns old docs | TechDocs collator has not reindexed | Check scheduler and last indexing run |
| `migrate --removeOriginal` reports `AccessDenied` | Identity lacks read/copy/delete permissions for migration | Grant scoped migration permissions and follow backup procedures |

### Quick Diagnostic Sequence

1. Identify the entity triplet and source commit.
2. Check whether local builder or external builder is active.
3. Confirm the latest generate/publish run.
4. Compare build metadata in the publisher with the metadata Reader receives.
5. Check backend cache and `readTimeout`.
6. If a CDN/proxy exists, inspect that layer's cache independently.
7. Verify storage objects and reader/publisher permissions.
8. Check the TechDocs search index if only search results are stale.

Never delete a bucket, cache store, or entire search index just because one entity shows stale content. Identify which layer holds the wrong content before performing broad operations.

## 15. Hands-On Exercise

**Scenario:** **DEVOPS_BACKSTAGE** has 120 Components using the external builder and AWS S3 publisher. Teams report that TechDocs occasionally still shows stale content after pull requests merge. The bucket is also growing in size even though several Components have been retired.

**Tasks:**

1. Distinguish publisher storage, backend cache, browser/CDN cache, and Search index.
2. Configure `techdocs.cache.ttl` and `readTimeout`; explain why `backend.cache` is required.
3. Design a workflow that runs only when `docs/**`, `mkdocs.yml`, or documentation assets change.
4. Use `techdocs-cli generate` and `publish --skip-if-unchanged`.
5. Identify build metadata and how the Reader detects stale content.
6. Design post-publish checks and a Refresh procedure.
7. Identify IAM permissions needed for reader, publisher, and stale object cleanup.
8. Build an inventory comparing existing entities with storage triplets.
9. Design dry-run, grace period, approval, and cleanup jobs for orphan sites.
10. Explain why `migrate --removeOriginal` is used only for case-sensitive triplet migration.
11. Verify the Search index after publishing or cleaning up a site.
12. Build a dashboard for freshness, cache latency, publish failures, and storage growth.

**Completion criteria:** Learners correctly diagnose causes of stale content; pipelines generate and publish sites accurately; cache invalidation functions; stale assets are cleaned on republish; orphan cleanup is controlled and audited; data requiring retention remains protected.

## 16. Pre-Production Checklist

- [ ] Publisher storage and backend cache are clearly distinguished.
- [ ] `techdocs.cache` is enabled only with an appropriate external publisher.
- [ ] `backend.cache` has a valid, monitored cache store.
- [ ] TTL and read timeout are chosen based on real latency/freshness metrics.
- [ ] Generate/publish pipelines run when docs sources change.
- [ ] Build validation occurs before publishing.
- [ ] `--skip-if-unchanged` is used where appropriate.
- [ ] Publisher has permissions to delete stale assets as needed.
- [ ] Reader identity has read-only storage access in the external model.
- [ ] Browser/CDN caches are treated as independent layers if used.
- [ ] Build timestamps and post-publish verification checks are in place.
- [ ] Inventory tracks entity triplets and publisher sites.
- [ ] Cleanup includes dry-run, owner validation, grace period, and approval.
- [ ] Backup/retention and audit logging exist for delete operations.
- [ ] `migrate --removeOriginal` is not used as a general cleanup command.
- [ ] Search index is checked after updates or cleanups.
- [ ] Dashboards track freshness, cache, publish, and storage growth.

## 17. Key Takeaways

Caching helps TechDocs read static assets faster; the generate/publish pipeline is what produces new documentation versions. With external publishers, `techdocs.cache` requires a valid `backend.cache` store; TTL is specified in milliseconds and the frontend uses build metadata to detect stale cache entries. On republish, the publisher needs permissions to clean stale assets from the old site. Sites for retired entities are a separate cleanup concern: compare Catalog inventory with storage, verify with owners, wait through a grace period, dry-run, back up, and delete the exact entity prefix. Separating caching, publishing, and cleanup keeps documentation fresh in **DEVOPS_BACKSTAGE**, reduces storage costs, and prevents accidental loss of needed data.

## References

- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs Sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — Using Cloud Storage for TechDocs Generated Files](https://backstage.io/docs/features/techdocs/using-cloud-storage/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — Troubleshooting TechDocs](https://backstage.io/docs/features/techdocs/troubleshooting/)
